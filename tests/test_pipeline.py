"""Offline tests for the pipeline (no API key needed)."""

import json
import unittest
from unittest import mock

from pipeline import run_pipeline

QUIZ = {
    "questions": [
        {"question": f"Question {i}?", "options": ["a", "b", "c", "d"],
         "correct_answer": 0, "explanation": "Because."}
        for i in range(5)
    ],
    "flashcards": [{"front": f"Front {i}", "back": "Back"} for i in range(5)],
}

REVIEW = {
    "accuracy": 80, "coverage": 70, "clarity": 90, "quiz_quality": 80,
    "strengths": ["clear"], "weaknesses": ["short"],
    "teaching_feedback": "ADD-EXAMPLE", "quiz_feedback": "HARDER-QUESTIONS",
}


class Fake:
    def __init__(self, fail_evaluation=False):
        self.prompts = []
        self.fail_evaluation = fail_evaluation

    def __call__(self, system, user):
        self.prompts.append(user)
        if "Teaching Agent in StudyMate" in system:
            return "# Lesson"
        if "Quiz Agent in StudyMate" in system:
            return json.dumps(QUIZ)
        if self.fail_evaluation:
            raise ValueError("bad key")
        return json.dumps(REVIEW)


def run(fake):
    with mock.patch("agents.teaching_agent.get_ai_response", fake), \
         mock.patch("agents.quiz_agent.get_ai_response", fake):
        return run_pipeline("Q-Learning", "Beginner")


class PipelineTests(unittest.TestCase):
    def test_full_cycle_passes_feedback(self):
        fake = Fake()
        result = run(fake)
        self.assertEqual(result["api_calls"], 6)
        self.assertEqual(len(result["steps"]), 6)
        self.assertEqual(result["errors"], [])
        self.assertIs(result["final"], result["refined"])
        self.assertIn("ADD-EXAMPLE", fake.prompts[3])
        self.assertIn("HARDER-QUESTIONS", fake.prompts[4])

    def test_evaluation_failure_keeps_original(self):
        result = run(Fake(fail_evaluation=True))
        self.assertIsNone(result["refined"])
        self.assertIsNotNone(result["final"]["quiz"])
        self.assertEqual(result["api_calls"], 3)
        self.assertEqual(len(result["errors"]), 1)


if __name__ == "__main__":
    unittest.main()
