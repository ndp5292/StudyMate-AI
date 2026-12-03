"""
Offline tests for the Quiz Agent, dataset and single-agent baseline.
The Gemini API is mocked, so no API key or network is needed.

Run from the repo root:
    python -m unittest tests.test_member1 -v
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agents import quiz_agent as qa  # noqa: E402
from evaluation import baseline as bl  # noqa: E402
from evaluation import dataset as ds  # noqa: E402


def make_quiz(n_questions=5, n_cards=5, correct=0):
    return {
        "questions": [
            {
                "question": f"Question {i}?",
                "options": [f"Q{i} option {j}" for j in range(4)],
                "correct_answer": correct,
                "explanation": f"Because of reason {i}.",
            }
            for i in range(n_questions)
        ],
        "flashcards": [
            {"front": f"Term {i}", "back": f"Definition {i}."}
            for i in range(n_cards)
        ],
    }


LESSON = "# Q-Learning\nQ-learning is an off-policy algorithm..."


class ExtractJsonTests(unittest.TestCase):

    def test_plain_json(self):
        self.assertEqual(qa.extract_json_object('{"a": 1}'), {"a": 1})

    def test_fenced_json(self):
        text = 'Here you go:\n```json\n{"a": 1}\n```\nEnjoy!'
        self.assertEqual(qa.extract_json_object(text), {"a": 1})

    def test_text_around_json(self):
        self.assertEqual(qa.extract_json_object('Sure! {"a": 1} Done.'), {"a": 1})

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            qa.extract_json_object("   ")

    def test_no_json_raises(self):
        with self.assertRaises(ValueError):
            qa.extract_json_object("no json here")


class ValidateQuizTests(unittest.TestCase):

    def test_valid_quiz_passes(self):
        quiz = qa.validate_quiz(make_quiz())
        self.assertEqual(len(quiz["questions"]), 5)
        self.assertEqual(len(quiz["flashcards"]), 5)

    def test_string_index_is_coerced(self):
        data = make_quiz()
        data["questions"][0]["correct_answer"] = "2"
        self.assertEqual(qa.validate_quiz(data)["questions"][0]["correct_answer"], 2)

    def test_wrong_question_count(self):
        with self.assertRaisesRegex(ValueError, "Expected 5 questions"):
            qa.validate_quiz(make_quiz(n_questions=4))

    def test_wrong_flashcard_count(self):
        with self.assertRaisesRegex(ValueError, "Expected 5 flashcards"):
            qa.validate_quiz(make_quiz(n_cards=6))

    def test_index_out_of_range(self):
        with self.assertRaisesRegex(ValueError, "0 to 3"):
            qa.validate_quiz(make_quiz(correct=4))

    def test_bool_index_rejected(self):
        data = make_quiz()
        data["questions"][0]["correct_answer"] = True
        with self.assertRaises(ValueError):
            qa.validate_quiz(data)

    def test_three_options_rejected(self):
        data = make_quiz()
        data["questions"][1]["options"] = ["a", "b", "c"]
        with self.assertRaisesRegex(ValueError, "exactly 4 options"):
            qa.validate_quiz(data)

    def test_duplicate_options_rejected(self):
        data = make_quiz()
        data["questions"][1]["options"] = ["a", "A", "b", "c"]
        with self.assertRaisesRegex(ValueError, "duplicate options"):
            qa.validate_quiz(data)

    def test_duplicate_questions_rejected(self):
        data = make_quiz()
        data["questions"][1]["question"] = data["questions"][0]["question"]
        with self.assertRaisesRegex(ValueError, "duplicates"):
            qa.validate_quiz(data)

    def test_missing_explanation(self):
        data = make_quiz()
        data["questions"][2]["explanation"] = ""
        with self.assertRaises(ValueError):
            qa.validate_quiz(data)


class BalanceTests(unittest.TestCase):

    def test_correct_answer_follows_its_text(self):
        quiz = qa.validate_quiz(make_quiz(correct=0))
        before = [q["options"][q["correct_answer"]] for q in quiz["questions"]]
        qa.balance_answer_positions(quiz, seed="x")
        after = [q["options"][q["correct_answer"]] for q in quiz["questions"]]
        self.assertEqual(before, after)

    def test_positions_vary_and_are_reproducible(self):
        a = qa.balance_answer_positions(qa.validate_quiz(make_quiz()), "seed")
        b = qa.balance_answer_positions(qa.validate_quiz(make_quiz()), "seed")
        self.assertEqual(a, b)
        positions = {q["correct_answer"] for q in a["questions"]}
        self.assertGreater(len(positions), 1)


class QuizAgentTests(unittest.TestCase):

    def test_success_first_try(self):
        with mock.patch.object(qa, "get_ai_response",
                               return_value=json.dumps(make_quiz())) as m:
            quiz = qa.quiz_agent("Q-Learning", LESSON, "Advanced")
        self.assertEqual(m.call_count, 1)
        self.assertEqual(qa.LAST_RUN_INFO["api_calls"], 1)
        self.assertEqual(set(quiz), {"questions", "flashcards"})

    def test_feedback_reaches_prompt(self):
        with mock.patch.object(qa, "get_ai_response",
                               return_value=json.dumps(make_quiz())) as m:
            qa.quiz_agent("Q-Learning", LESSON, "Advanced",
                          feedback="Add a question on epsilon-greedy.")
        user_prompt = m.call_args[0][1]
        self.assertIn("Add a question on epsilon-greedy.", user_prompt)
        self.assertIn(LESSON, user_prompt)

    def test_retry_after_bad_output(self):
        replies = ["not json", json.dumps(make_quiz())]
        with mock.patch.object(qa, "get_ai_response", side_effect=replies) as m:
            quiz = qa.quiz_agent("Q-Learning", LESSON)
        self.assertEqual(m.call_count, 2)
        self.assertIn("rejected", m.call_args[0][1])
        self.assertEqual(len(quiz["questions"]), 5)

    def test_gives_up_with_clear_error(self):
        with mock.patch.object(qa, "get_ai_response", return_value="nope"):
            with self.assertRaises(qa.QuizGenerationError):
                qa.quiz_agent("Q-Learning", LESSON)
        self.assertEqual(qa.LAST_RUN_INFO["api_calls"], qa.MAX_ATTEMPTS)

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            qa.quiz_agent("", LESSON)
        with self.assertRaises(ValueError):
            qa.quiz_agent("Topic", "")
        with self.assertRaises(ValueError):
            qa.quiz_agent("Topic", LESSON, level="Expert")


class BackoffTests(unittest.TestCase):

    def test_retries_on_503_then_succeeds(self):
        busy = RuntimeError("503 UNAVAILABLE. This model is currently experiencing high demand.")
        waits = []
        with mock.patch.object(qa, "get_ai_response",
                               side_effect=[busy, json.dumps(make_quiz())]):
            with mock.patch.object(qa.time, "sleep", side_effect=waits.append):
                quiz = qa.quiz_agent("Q-Learning", LESSON)
        self.assertEqual(len(quiz["questions"]), 5)
        self.assertEqual(waits, [qa.BACKOFF_SECONDS[0]])
        self.assertEqual(qa.LAST_RUN_INFO["api_calls"], 2)

    def test_gives_up_after_backoff(self):
        busy = RuntimeError("429 RESOURCE_EXHAUSTED")
        with mock.patch.object(qa, "get_ai_response", side_effect=busy):
            with mock.patch.object(qa.time, "sleep"):
                with self.assertRaises(RuntimeError):
                    qa.quiz_agent("Q-Learning", LESSON)

    def test_non_transient_error_not_retried(self):
        with mock.patch.object(qa, "get_ai_response",
                               side_effect=ValueError("GEMINI_API_KEY is missing.")) as m:
            with self.assertRaises(ValueError):
                qa.quiz_agent("Q-Learning", LESSON)
        self.assertEqual(m.call_count, 1)

    def test_baseline_counts_retried_calls(self):
        busy = RuntimeError("503 UNAVAILABLE")
        reply = f"# Guide\n{bl.QUIZ_MARKER}\n{json.dumps(make_quiz())}"
        with mock.patch.object(qa, "get_ai_response", side_effect=[busy, reply]):
            with mock.patch.object(qa.time, "sleep"):
                result = bl.single_agent_baseline("Q-Learning")
        self.assertEqual(result["api_calls"], 2)


class DatasetTests(unittest.TestCase):

    def test_dataset_shape(self):
        topics = ds.load_topics()
        self.assertEqual(len(topics), 20)
        self.assertEqual(len({t["id"] for t in topics}), 20)
        for t in topics:
            self.assertIn(t["level"], qa.VALID_LEVELS)
            self.assertTrue(t["reference_answer"])
            self.assertGreaterEqual(len(t["key_concepts"]), 5)
            self.assertGreaterEqual(len(t["key_facts"]), 3)
            for c in t["key_concepts"]:
                self.assertTrue(c["keywords"])
                for k in c["keywords"]:
                    self.assertEqual(k, k.lower())

    def test_reference_answers_cover_their_own_concepts(self):
        # Sanity check on the keywords: each reference answer should
        # mention most of its own key concepts.
        for t in ds.load_topics():
            cov = ds.keyword_coverage(t["reference_answer"], t)["coverage"]
            self.assertGreaterEqual(cov, 70, f"{t['id']} reference coverage {cov}")

    def test_keyword_coverage(self):
        t = ds.get_topic("T14")
        report = ds.keyword_coverage("Q-learning is off-policy and model-free.", t)
        self.assertIn("Off-policy", report["covered"])
        self.assertIn("Model-free", report["covered"])
        self.assertIn("Deep Q-networks", report["missing"])


class BaselineTests(unittest.TestCase):

    def reply(self):
        return f"# Study guide\nSome content.\n{bl.QUIZ_MARKER}\n{json.dumps(make_quiz())}"

    def test_single_call(self):
        with mock.patch.object(qa, "get_ai_response", return_value=self.reply()) as m:
            result = bl.single_agent_baseline("Q-Learning", "Advanced")
        self.assertEqual(m.call_count, 1)
        self.assertEqual(result["api_calls"], 1)
        self.assertTrue(result["lesson"].startswith("# Study guide"))
        self.assertEqual(len(result["quiz"]["questions"]), 5)

    def test_missing_marker_retries(self):
        with mock.patch.object(qa, "get_ai_response",
                               side_effect=["just a lesson", self.reply()]):
            result = bl.single_agent_baseline("Q-Learning")
        self.assertEqual(result["api_calls"], 2)
        self.assertEqual(len(result["errors"]), 1)

    def test_runner_writes_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "baseline.json")
            with mock.patch.object(qa, "get_ai_response", return_value=self.reply()):
                bl.run_on_dataset(limit=2, delay=0, output=out)
            with open(out) as f:
                saved = json.load(f)
        self.assertEqual(len(saved["runs"]), 2)
        self.assertTrue(all(r["status"] == "ok" for r in saved["runs"]))
        self.assertIn("coverage", saved["runs"][0]["lesson_keyword_coverage"])


if __name__ == "__main__":
    unittest.main()
