"""
Helpers for the StudyMate AI evaluation dataset (data/topics.json).

    load_topics(level=None, domain=None) -> list of topic dicts
    get_topic(topic_id) -> topic dict
    keyword_coverage(text, topic_entry) -> coverage report

keyword_coverage is a simple, model-independent coverage measure: a key
concept counts as covered when any of its keywords appears in the text
(case-insensitive). It is meant to sit alongside the Evaluation Agent's
own scores, so results do not depend only on an LLM grading itself.
"""

import json
from pathlib import Path


DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "topics.json"


def _load_file(path=DATA_PATH):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_topics(level=None, domain=None, path=DATA_PATH):
    topics = _load_file(path)["topics"]
    if level:
        topics = [t for t in topics if t["level"] == level]
    if domain:
        topics = [t for t in topics if t["domain"] == domain]
    return topics


def get_topic(topic_id, path=DATA_PATH):
    for topic in _load_file(path)["topics"]:
        if topic["id"] == topic_id:
            return topic
    raise KeyError(f"No topic with id {topic_id!r} in {path}.")


def keyword_coverage(text, topic_entry):
    """
    Returns:
        {
          "coverage": 0-100 percentage of key concepts mentioned,
          "covered": [concept names],
          "missing": [concept names]
        }
    """
    haystack = (text or "").lower()
    covered, missing = [], []

    for concept in topic_entry["key_concepts"]:
        if any(k.lower() in haystack for k in concept["keywords"]):
            covered.append(concept["concept"])
        else:
            missing.append(concept["concept"])

    total = len(covered) + len(missing)
    return {
        "coverage": round(100 * len(covered) / total, 1) if total else 0.0,
        "covered": covered,
        "missing": missing,
    }


def quiz_to_text(quiz):
    """Flatten a quiz dict into plain text, e.g. for keyword_coverage."""
    parts = []
    for q in quiz.get("questions", []):
        parts.append(q["question"])
        parts.extend(q["options"])
        parts.append(q["explanation"])
    for card in quiz.get("flashcards", []):
        parts.append(card["front"])
        parts.append(card["back"])
    return "\n".join(parts)


if __name__ == "__main__":
    topics = load_topics()
    print(f"{len(topics)} topics in {DATA_PATH.name}")
    for t in topics:
        print(f"  {t['id']}  {t['level']:<12} {t['domain']:<24} {t['topic']}")
