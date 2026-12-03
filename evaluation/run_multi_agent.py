"""
Run the multi-agent pipeline over data/topics.json.

    python -m evaluation.run_multi_agent --limit 2   # smoke test
    python -m evaluation.run_multi_agent             # all 20 topics

Results go to results/multi_agent_results.json after every topic.
Re-running skips topics that already completed fully.
"""

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from config import MODEL
from evaluation.dataset import keyword_coverage, load_topics, quiz_to_text
from pipeline import run_pipeline

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "results" / "multi_agent_results.json"


def summarize(version, entry):
    if not version:
        return None
    quiz = version["quiz"]
    return {
        **version,
        "lesson_keyword_coverage": keyword_coverage(version["lesson"], entry),
        "quiz_keyword_coverage": (
            keyword_coverage(quiz_to_text(quiz), entry) if quiz else None),
    }


def is_complete(result):
    refined = result["refined"]
    return bool(refined and refined["evaluation"])


def run(limit=None, delay=5.0, output=OUTPUT):
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        report = json.loads(output.read_text(encoding="utf-8"))
    else:
        report = {
            "system": "multi_agent",
            "model": MODEL,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "runs": [],
        }

    done = {r["topic_id"] for r in report["runs"] if r["status"] == "ok"}
    topics = load_topics()[:limit]

    for i, entry in enumerate(topics, start=1):
        if entry["id"] in done:
            continue
        print(f"[{i}/{len(topics)}] {entry['id']} {entry['topic']}", flush=True)
        record = {"topic_id": entry["id"], "topic": entry["topic"],
                  "level": entry["level"]}
        try:
            result = run_pipeline(entry["topic"], entry["level"])
            record.update({
                "status": "ok" if is_complete(result) else "incomplete",
                "execution_time": result["execution_time"],
                "api_calls": result["api_calls"],
                "errors": result["errors"],
                "original": summarize(result["original"], entry),
                "refined": summarize(result["refined"], entry),
            })
        except Exception as error:
            record.update({"status": "failed", "error": str(error)})
        print(f"    {record['status']}", flush=True)

        report["runs"] = [r for r in report["runs"]
                          if r["topic_id"] != entry["id"]] + [record]
        output.write_text(json.dumps(report, indent=2, ensure_ascii=False),
                          encoding="utf-8")
        time.sleep(delay)

    ok = sum(r["status"] == "ok" for r in report["runs"])
    print(f"Complete runs: {ok}/{len(topics)}. Saved to {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--delay", type=float, default=5.0)
    args = parser.parse_args()
    run(args.limit, args.delay)
