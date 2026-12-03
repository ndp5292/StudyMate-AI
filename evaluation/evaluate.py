"""
Experiment runner: single-agent baseline vs. multi-agent system.

For every topic in data/topics.json (same topic, same level, same
model and settings for both systems) it:

    1. runs the single-agent baseline            (1 API call)
    2. runs the multi-agent pipeline with one
       feedback/refinement cycle                 (about 6 API calls)
    3. grades baseline, multi-agent initial and
       multi-agent refined output with the same
       blind, reference-based grader             (3 grading calls)

so roughly 10 model calls per topic, 200 for all 20 topics. Grading
calls are research overhead and are NOT counted in a system's
"api_calls".

Nothing is fabricated: a failed step is recorded as an error with no
numbers, and the report only uses topics where data exists.

Baseline reuse: Member 1 already ran the baseline on every topic and
saved the lessons and quizzes in results/baseline_results.json. With
--reuse-baseline those saved outputs are graded instead of being
generated again, so the baseline numbers match what was reported and
about 20 model calls are saved. A saved run is used only if its status
is "ok" and its level matches the topic's level; otherwise the
baseline is run live.

Run from the repository root (needs GEMINI_API_KEY in .env):

    python -m evaluation.evaluate --limit 2 --reuse-baseline   # trial
    python -m evaluation.evaluate --reuse-baseline --resume    # full run
    python -m evaluation.evaluate --ids T04,T07

Outputs:
    results/experiment_results.json   metrics per topic (used by report)
    results/raw/<topic id>.json       lessons, quizzes, internal
                                      evaluations, grading details
"""

import argparse
import json
import os
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DEFAULT_TOPICS = ROOT / "data" / "topics.json"
DEFAULT_OUTPUT = ROOT / "results" / "experiment_results.json"
DEFAULT_RAW_DIR = ROOT / "results" / "raw"
DEFAULT_BASELINE = ROOT / "results" / "baseline_results.json"


def load_topics(path):

    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)

    topics = data["topics"]

    if not topics:
        raise ValueError("No topics found in dataset.")

    return topics


def load_saved_baselines(path):
    """Read results/baseline_results.json into {topic_id: result}.

    Each result has the same keys single_agent_baseline() returns
    (lesson, quiz, api_calls, execution_time) plus the level it was
    run at. Failed runs are skipped.
    """

    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)

    saved = {}

    for run in data.get("runs", []):

        if run.get("status") != "ok":
            continue

        saved[run["topic_id"]] = {
            "lesson": run["lesson"],
            "quiz": run["quiz"],
            "api_calls": run["api_calls"],
            "execution_time": run["execution_time"],
            "level": run["level"],
            "reused": True
        }

    return saved


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _write_json(path, payload):
    """Write JSON atomically so an interrupted run never corrupts it."""

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    temp = path.with_suffix(path.suffix + ".tmp")

    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)

    os.replace(temp, path)


def _grade(grader_fn, entry, lesson, quiz, label, errors):
    """Grade one artifact; on failure record the error and return None."""

    try:
        return grader_fn(entry, lesson, quiz)

    except Exception as error:
        errors.append(f"grading {label}: {error}")
        return None


def evaluate_topic(
    entry, baseline_fn, multi_fn, grader_fn, saved_baseline=None
):
    """Run both systems on one topic.

    Returns (record, raw): record holds metrics only; raw holds the
    generated materials for transparency.
    """

    topic = entry["topic"]
    level = entry["level"]

    errors = []
    raw = {"id": entry["id"], "topic": topic, "level": level}

    record = {
        "id": entry["id"],
        "topic": topic,
        "category": entry.get("domain", entry.get("category")),
        "level": level,
        "timestamp": _now(),
        "baseline": None,
        "multi_initial": None,
        "multi_refined": None,
        "multi_agent": None,
        "errors": errors
    }

    # --- Single-agent baseline -----------------------------------
    try:
        if saved_baseline and saved_baseline.get("level") == level:
            baseline = saved_baseline
        else:
            baseline = baseline_fn(topic, level)

        grade = _grade(
            grader_fn, entry, baseline["lesson"], baseline["quiz"],
            "baseline", errors
        )

        record["baseline"] = {
            # Member 1's baseline reports "execution_time".
            "duration": baseline.get(
                "execution_time", baseline.get("duration")
            ),
            "api_calls": baseline["api_calls"],
            "reused_saved_output": bool(baseline.get("reused")),
            "grade": grade
        }

        raw["baseline"] = {
            "lesson": baseline["lesson"],
            "quiz": baseline["quiz"],
            "grade": grade
        }

    except Exception as error:
        errors.append(f"baseline: {error}")

    # --- Multi-agent system --------------------------------------
    try:
        multi = multi_fn(topic, level)

        initial = multi["initial"]
        refined = multi["refined"]

        initial_grade = _grade(
            grader_fn, entry, initial["lesson"], initial["quiz"],
            "multi-agent initial", errors
        )

        refined_grade = (
            _grade(
                grader_fn, entry, refined["lesson"], refined["quiz"],
                "multi-agent refined", errors
            )
            if refined else None
        )

        record["multi_initial"] = {"grade": initial_grade}
        record["multi_refined"] = {"grade": refined_grade}

        record["multi_agent"] = {
            "duration": multi["duration"],
            "api_calls": multi["api_calls"],
            "internal_initial": initial["evaluation"],
            "internal_refined": (
                refined["evaluation"] if refined else None
            )
        }

        raw["multi_agent"] = {
            "initial": {**initial, "grade": initial_grade},
            "refined": (
                {**refined, "grade": refined_grade} if refined else None
            ),
            "agent_log": multi["agent_log"]
        }

    except Exception as error:
        errors.append(f"multi-agent: {error}")

    complete = all(
        record[key] and record[key].get("grade")
        for key in ("baseline", "multi_initial", "multi_refined")
    )

    record["status"] = "complete" if complete else "incomplete"

    return record, raw


def run_experiment(
    topics,
    *,
    baseline_fn,
    multi_fn,
    grader_fn,
    output_path=DEFAULT_OUTPUT,
    raw_dir=DEFAULT_RAW_DIR,
    resume=False,
    sleep=0.0,
    saved_baselines=None,
    log=print
):
    """Run the experiment over topics and save results incrementally."""

    output_path = Path(output_path)
    raw_dir = Path(raw_dir)

    results = {}
    meta = {"started": _now()}

    if resume and output_path.exists():

        with open(output_path, encoding="utf-8") as handle:
            previous = json.load(handle)

        meta = previous.get("meta", meta)

        results = {
            item["id"]: item
            for item in previous.get("results", [])
            if item.get("status") == "complete"
        }

        log(f"Resuming: {len(results)} completed topic(s) kept.")

    for position, entry in enumerate(topics, start=1):

        if entry["id"] in results:
            log(f"[{position}/{len(topics)}] {entry['topic']}: skipped")
            continue

        log(f"[{position}/{len(topics)}] {entry['topic']} "
            f"({entry['level']})")

        started = time.perf_counter()

        record, raw = evaluate_topic(
            entry, baseline_fn, multi_fn, grader_fn,
            (saved_baselines or {}).get(entry["id"])
        )

        results[entry["id"]] = record

        _write_json(raw_dir / f"{entry['id']}.json", raw)

        meta["updated"] = _now()

        _write_json(output_path, {
            "meta": meta,
            "results": sorted(results.values(), key=lambda r: r["id"])
        })

        log(f"    {record['status']} in "
            f"{time.perf_counter() - started:.1f}s"
            + (f" | errors: {len(record['errors'])}"
               if record["errors"] else ""))

        if sleep and position < len(topics):
            time.sleep(sleep)

    return sorted(results.values(), key=lambda r: r["id"])


def _parse_args():

    parser = argparse.ArgumentParser(
        description="Run the baseline vs. multi-agent experiment."
    )

    parser.add_argument("--topics", default=str(DEFAULT_TOPICS))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--raw-dir", default=str(DEFAULT_RAW_DIR))
    parser.add_argument(
        "--limit", type=int, default=None,
        help="only run the first N topics (after --ids filtering)"
    )
    parser.add_argument(
        "--ids", default=None,
        help="comma-separated topic ids to run, e.g. T01,T04,T07"
    )
    parser.add_argument(
        "--reuse-baseline", nargs="?", const=str(DEFAULT_BASELINE),
        default=None, metavar="FILE",
        help="grade saved baseline outputs from FILE (default "
             "results/baseline_results.json) instead of regenerating"
    )
    parser.add_argument(
        "--resume", action="store_true",
        help="keep completed topics from an existing results file"
    )
    parser.add_argument(
        "--sleep", type=float, default=2.0,
        help="seconds to pause between topics (rate limits)"
    )

    return parser.parse_args()


def main():

    args = _parse_args()

    # Imported here so the module can be imported (and tested)
    # without an API client or key.
    import config
    from evaluation.baseline import single_agent_baseline
    from evaluation.grader import grade_against_reference
    from evaluation.refinement import run_multi_agent

    topics = load_topics(args.topics)

    if args.ids:
        wanted = {part.strip().upper() for part in args.ids.split(",")}
        topics = [t for t in topics if t["id"].upper() in wanted]

    if args.limit:
        topics = topics[:args.limit]

    if not topics:
        raise SystemExit("No topics selected.")

    saved = None

    if args.reuse_baseline:
        saved = load_saved_baselines(args.reuse_baseline)
        print(f"Reusing {len(saved)} saved baseline run(s) from "
              f"{args.reuse_baseline}")

    per_topic = 9 if saved else 10

    print(f"Model: {getattr(config, 'MODEL', 'unknown')}")
    print(f"Topics: {len(topics)} | about {len(topics) * per_topic} "
          f"model calls ({'' if saved else 'baseline 1 + '}"
          f"multi-agent ~6 + grading 3 per topic)")

    run_experiment(
        topics,
        baseline_fn=single_agent_baseline,
        multi_fn=run_multi_agent,
        grader_fn=grade_against_reference,
        output_path=args.output,
        raw_dir=args.raw_dir,
        resume=args.resume,
        sleep=args.sleep,
        saved_baselines=saved
    )

    print(f"\nSaved results to {args.output}")
    print("Next: python -m evaluation.report")


if __name__ == "__main__":
    main()
