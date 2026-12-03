"""
Single-agent baseline for StudyMate AI.

One agent, one prompt, one API call: it writes the study guide AND the
quiz and flashcards together, with no specialised roles and no feedback
loop. Its output has the same shape as the multi-agent pipeline
(a Markdown lesson plus a quiz dict that passes the same validation as
the Quiz Agent), so the two systems can be scored with identical
metrics, topics, levels and model settings.

Use from code:
    from evaluation.baseline import single_agent_baseline
    result = single_agent_baseline("Q-Learning", "Advanced")

Run over the dataset (from the repo root):
    python -m evaluation.baseline                 # all 20 topics, each at its own level
    python -m evaluation.baseline --limit 3       # quick smoke test
    python -m evaluation.baseline --all-levels    # every topic at all 3 levels (60 runs)

Results are written to results/baseline_results.json.
"""

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import MODEL  # noqa: E402
from agents.quiz_agent import (  # noqa: E402
    MAX_ATTEMPTS,
    NUM_FLASHCARDS,
    NUM_QUESTIONS,
    OUTPUT_SCHEMA,
    VALID_LEVELS,
    balance_answer_positions,
    call_with_backoff,
    extract_json_object,
    validate_quiz,
)
from evaluation.dataset import (  # noqa: E402
    keyword_coverage,
    load_topics,
    quiz_to_text,
)


QUIZ_MARKER = "===QUIZ_JSON==="

SYSTEM_PROMPT = """
You are StudyMate, an AI tutor. You work alone: you write the study
guide and the quiz yourself in a single response.

Make the content accurate, structured, easy to understand, and suited
to the student's level. Each quiz question has exactly 4 options and
exactly one correct answer. Do not use "All of the above" or "None of
the above", and do not refer to options by letter or position in
explanations. Keep all four options similar in length and level of
detail so the correct one does not stand out.
"""


def build_user_prompt(topic, level, previous_error=""):
    prompt = f"""
Topic: {topic}
Student level: {level}

Part 1. Write a study guide in Markdown containing:
1. Introduction
2. Key concepts
3. Detailed explanation
4. Practical examples
5. Common misconceptions
6. Summary

Part 2. On a new line write exactly {QUIZ_MARKER}
Then write a single JSON object (no code fences) with exactly
{NUM_QUESTIONS} multiple-choice questions and {NUM_FLASHCARDS} flashcards
about the study guide. "correct_answer" is the zero-based index (0 to 3)
of the correct option. Use exactly this structure:
{OUTPUT_SCHEMA}
"""

    if previous_error:
        prompt += f"""
Your previous response was rejected for this reason:
{previous_error}
Return the full response again (study guide, marker, JSON) with the
problem fixed.
"""

    return prompt


def parse_response(text):
    """Split the single response into (lesson, quiz)."""
    if not text or QUIZ_MARKER not in text:
        raise ValueError(
            f"Response is missing the '{QUIZ_MARKER}' separator line."
        )

    lesson, quiz_text = text.split(QUIZ_MARKER, 1)
    lesson = lesson.strip()

    if not lesson:
        raise ValueError("The study guide part of the response is empty.")

    quiz = validate_quiz(extract_json_object(quiz_text))
    return lesson, quiz


def single_agent_baseline(topic, level="Beginner"):
    """
    Returns:
        {
          "lesson": str,
          "quiz": {"questions": [...], "flashcards": [...]},
          "api_calls": int,
          "execution_time": float seconds,
          "errors": [validation errors from rejected attempts]
        }

    Raises RuntimeError if no valid output is produced after retries.
    """
    if not isinstance(topic, str) or not topic.strip():
        raise ValueError("Baseline: 'topic' must be a non-empty string.")
    if level not in VALID_LEVELS:
        raise ValueError(
            f"Baseline: 'level' must be one of {', '.join(VALID_LEVELS)}."
        )

    topic = topic.strip()
    start = time.perf_counter()
    api_calls = 0
    errors = []
    previous_error = ""

    def count_call():
        nonlocal api_calls
        api_calls += 1

    for _ in range(MAX_ATTEMPTS):
        response = call_with_backoff(
            SYSTEM_PROMPT,
            build_user_prompt(topic, level, previous_error),
            on_call=count_call,
        )

        try:
            lesson, quiz = parse_response(response)
        except ValueError as error:
            previous_error = str(error)
            errors.append(previous_error)
            continue

        # Same answer-position shuffling as the Quiz Agent, so neither
        # system gets an advantage from where the correct option sits.
        quiz = balance_answer_positions(quiz, seed=f"{topic}|{level}")

        return {
            "lesson": lesson,
            "quiz": quiz,
            "api_calls": api_calls,
            "execution_time": round(time.perf_counter() - start, 3),
            "errors": errors,
        }

    raise RuntimeError(
        f"Baseline failed after {MAX_ATTEMPTS} attempts. "
        f"Last problem: {previous_error}"
    )


# ----------------------------------------------------------------------
# Dataset runner
# ----------------------------------------------------------------------

def run_on_dataset(limit=None, all_levels=False, delay=2.0,
                   output=ROOT / "results" / "baseline_results.json"):
    topics = load_topics()
    if limit:
        topics = topics[:limit]

    jobs = [
        (t, level)
        for t in topics
        for level in (VALID_LEVELS if all_levels else [t["level"]])
    ]

    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)

    report = {
        "system": "single_agent_baseline",
        "model": MODEL,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "runs": [],
    }

    for i, (entry, level) in enumerate(jobs, start=1):
        label = f"[{i}/{len(jobs)}] {entry['id']} {entry['topic']} ({level})"
        print(f"{label} ...", flush=True)

        record = {
            "topic_id": entry["id"],
            "topic": entry["topic"],
            "domain": entry["domain"],
            "level": level,
        }

        try:
            result = single_agent_baseline(entry["topic"], level)
            record.update({
                "status": "ok",
                "execution_time": result["execution_time"],
                "api_calls": result["api_calls"],
                "lesson_keyword_coverage": keyword_coverage(
                    result["lesson"], entry
                ),
                "quiz_keyword_coverage": keyword_coverage(
                    quiz_to_text(result["quiz"]), entry
                ),
                "lesson": result["lesson"],
                "quiz": result["quiz"],
                "errors": result["errors"],
            })
            print(
                f"    ok in {result['execution_time']:.1f}s, "
                f"lesson coverage "
                f"{record['lesson_keyword_coverage']['coverage']}%"
            )
        except Exception as error:  # keep going; record the failure
            record.update({"status": "failed", "error": str(error)})
            print(f"    FAILED: {error}")

        report["runs"].append(record)

        # Save after every run so a crash or rate limit loses nothing.
        with open(output, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)

        if delay and i < len(jobs):
            time.sleep(delay)

    ok = [r for r in report["runs"] if r["status"] == "ok"]
    print(f"\nDone: {len(ok)}/{len(jobs)} succeeded. Saved to {output}")
    if ok:
        avg_time = sum(r["execution_time"] for r in ok) / len(ok)
        avg_cov = sum(
            r["lesson_keyword_coverage"]["coverage"] for r in ok
        ) / len(ok)
        print(f"Average time: {avg_time:.1f}s | "
              f"Average lesson keyword coverage: {avg_cov:.1f}%")

    return report


def main():
    parser = argparse.ArgumentParser(
        description="Run the single-agent baseline on data/topics.json."
    )
    parser.add_argument("--limit", type=int, default=None,
                        help="Only run the first N topics.")
    parser.add_argument("--all-levels", action="store_true",
                        help="Run every topic at all three levels.")
    parser.add_argument("--delay", type=float, default=2.0,
                        help="Seconds to wait between runs (rate limits).")
    parser.add_argument("--output", default=str(
        ROOT / "results" / "baseline_results.json"))
    args = parser.parse_args()

    run_on_dataset(args.limit, args.all_levels, args.delay, args.output)


if __name__ == "__main__":
    main()
