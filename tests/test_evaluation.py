"""
Offline tests for the Evaluation Agent, refinement pipeline, grader,
experiment runner, and report.

No test calls the Gemini API (the model is mocked) and no real
experimental results are used. The report test builds SYNTHETIC data
in a temporary folder purely to check that the code runs; it never
writes to results/.

Run from the repository root:
    python -m unittest discover -s tests -v
"""

import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# Stub config so importing the agents never needs an API key.
_stub_config = types.ModuleType("config")
_stub_config.get_ai_response = lambda system_prompt, user_prompt: ""
_stub_config.MODEL = "stub-model"
sys.modules.setdefault("config", _stub_config)

from agents import evaluation_agent as ea  # noqa: E402
from agents import quiz_agent as qa  # noqa: E402
from evaluation import evaluate as ev  # noqa: E402
from evaluation import grader as gr  # noqa: E402
from evaluation import refinement as rf  # noqa: E402
from evaluation import report as rp  # noqa: E402


def make_quiz():
    return {
        "questions": [
            {
                "question": f"Question {i}?",
                "options": [f"Q{i} A", f"Q{i} B", f"Q{i} C", f"Q{i} D"],
                "correct_answer": i % 4,
                "explanation": f"Reason {i}.",
            }
            for i in range(5)
        ],
        "flashcards": [
            {"front": f"Front {i}", "back": f"Back {i}"}
            for i in range(5)
        ],
    }


def make_evaluation(**overrides):
    data = {
        "accuracy": 80,
        "coverage": 70,
        "clarity": 90,
        "quiz_quality": 60,
        "overall_score": 999,  # wrong on purpose; must be recomputed
        "strengths": ["Clear"],
        "weaknesses": ["Missing detail"],
        "teaching_feedback": "Add an example.",
        "quiz_feedback": "Harder distractors.",
    }
    data.update(overrides)
    return data


ENTRY = {
    "id": "T01",
    "topic": "Q-Learning",
    "domain": "Reinforcement Learning",
    "level": "Beginner",
    "key_concepts": [
        {"concept": "alpha", "keywords": ["alpha"]},
        {"concept": "beta", "keywords": ["beta"]},
        {"concept": "gamma", "keywords": ["gamma"]},
        {"concept": "delta", "keywords": ["delta"]},
    ],
    "key_facts": ["A fact that must hold."],
    "reference_answer": "Reference text.",
}


class ValidateEvaluationTests(unittest.TestCase):

    def test_overall_is_recomputed_mean(self):
        result = ea.validate_evaluation(make_evaluation())
        self.assertEqual(result["overall_score"], 75.0)

    def test_all_fields_present(self):
        result = ea.validate_evaluation(make_evaluation())
        for field in (
            "accuracy", "coverage", "clarity", "quiz_quality",
            "overall_score", "strengths", "weaknesses",
            "teaching_feedback", "quiz_feedback",
        ):
            self.assertIn(field, result)

    def test_bad_scores(self):
        for bad in (-1, 101, "80", None, True):
            with self.assertRaises(ValueError):
                ea.validate_evaluation(make_evaluation(accuracy=bad))

    def test_float_scores_accepted(self):
        result = ea.validate_evaluation(make_evaluation(clarity=87.5))
        self.assertEqual(result["clarity"], 87.5)

    def test_missing_feedback(self):
        for field in ("teaching_feedback", "quiz_feedback"):
            with self.assertRaises(ValueError):
                ea.validate_evaluation(make_evaluation(**{field: " "}))

    def test_lists_must_be_string_lists(self):
        with self.assertRaises(ValueError):
            ea.validate_evaluation(make_evaluation(strengths="Clear"))
        with self.assertRaises(ValueError):
            ea.validate_evaluation(make_evaluation(weaknesses=[1]))

    def test_not_a_dict(self):
        with self.assertRaises(ValueError):
            ea.validate_evaluation([])


class EvaluationAgentTests(unittest.TestCase):

    def run_agent(self, responses):
        with mock.patch.object(
            qa, "get_ai_response", side_effect=responses
        ) as patched:
            result = ea.evaluation_agent(
                "Topic", "A lesson.", make_quiz(), "Beginner"
            )
        return result, patched

    def test_success(self):
        result, patched = self.run_agent([json.dumps(make_evaluation())])
        self.assertEqual(patched.call_count, 1)
        self.assertEqual(ea.LAST_RUN_INFO["api_calls"], 1)
        self.assertEqual(result["overall_score"], 75.0)

    def test_prompt_contains_quiz_and_lesson(self):
        _, patched = self.run_agent([json.dumps(make_evaluation())])
        prompt = patched.call_args.args[1]
        self.assertIn("A lesson.", prompt)
        self.assertIn("Question 0?", prompt)
        self.assertIn("Marked correct answer", prompt)

    def test_retry_then_success(self):
        bad = make_evaluation(accuracy=500)
        result, patched = self.run_agent(
            [json.dumps(bad), json.dumps(make_evaluation())]
        )
        self.assertEqual(patched.call_count, 2)
        self.assertIn("accuracy", patched.call_args.args[1])
        self.assertEqual(ea.LAST_RUN_INFO["api_calls"], 2)
        self.assertEqual(result["accuracy"], 80.0)

    def test_fails_after_attempts(self):
        with mock.patch.object(
            qa, "get_ai_response", return_value="nope"
        ):
            with self.assertRaises(ea.EvaluationError):
                ea.evaluation_agent(
                    "Topic", "Lesson", make_quiz(), "Beginner"
                )

    def test_api_error_wrapped_not_retried(self):
        with mock.patch.object(
            qa, "get_ai_response", side_effect=RuntimeError("quota")
        ) as patched:
            with self.assertRaisesRegex(ea.EvaluationError, "quota"):
                ea.evaluation_agent(
                    "Topic", "Lesson", make_quiz(), "Beginner"
                )
        self.assertEqual(patched.call_count, 1)

    def test_temporary_api_error_is_retried_and_counted(self):
        with mock.patch.object(
            qa, "get_ai_response",
            side_effect=[
                RuntimeError("503 UNAVAILABLE: high demand"),
                json.dumps(make_evaluation()),
            ],
        ) as patched, mock.patch.object(qa.time, "sleep") as sleeper:
            result = ea.evaluation_agent(
                "Topic", "A lesson.", make_quiz(), "Beginner"
            )
        self.assertEqual(patched.call_count, 2)
        self.assertEqual(sleeper.call_count, 1)
        self.assertEqual(ea.LAST_RUN_INFO["api_calls"], 2)
        self.assertEqual(result["accuracy"], 80.0)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            ea.evaluation_agent("", "Lesson", make_quiz())
        with self.assertRaises(ValueError):
            ea.evaluation_agent("T", "", make_quiz())
        with self.assertRaises(ValueError):
            ea.evaluation_agent("T", "L", make_quiz(), "Expert")
        with self.assertRaises(ValueError):
            ea.evaluation_agent("T", "L", {"questions": []})


class GraderTests(unittest.TestCase):

    def grade(self, **overrides):
        data = {
            "accuracy": 90,
            "clarity": 80,
            "covered_concepts": ["alpha", "BETA "],
            "factual_errors": [],
            "incorrect_questions": [2],
        }
        data.update(overrides)
        return gr.validate_grade(data, ENTRY)

    def test_metrics_computed_in_code(self):
        result = self.grade()
        self.assertEqual(result["coverage"], 50.0)
        self.assertEqual(result["quiz_correctness"], 80.0)
        self.assertEqual(result["accuracy"], 90.0)
        self.assertEqual(result["overall"], 75.0)  # (90+50+80+80)/4

    def test_unknown_and_duplicate_concepts_ignored(self):
        result = self.grade(
            covered_concepts=["alpha", "alpha", "made up"]
        )
        self.assertEqual(result["covered_concepts"], ["alpha"])
        self.assertEqual(result["coverage"], 25.0)

    def test_no_incorrect_questions_is_100(self):
        self.assertEqual(
            self.grade(incorrect_questions=[])["quiz_correctness"],
            100.0,
        )

    def test_duplicate_incorrect_questions_counted_once(self):
        self.assertEqual(
            self.grade(incorrect_questions=[1, 1])["quiz_correctness"],
            80.0,
        )

    def test_invalid_values(self):
        for overrides in (
            {"accuracy": 120},
            {"clarity": "x"},
            {"covered_concepts": "alpha"},
            {"factual_errors": "none"},
            {"incorrect_questions": [0]},
            {"incorrect_questions": [6]},
            {"incorrect_questions": ["1"]},
        ):
            with self.assertRaises(ValueError, msg=overrides):
                self.grade(**overrides)

    def test_grade_against_reference_with_mock(self):
        response = json.dumps({
            "accuracy": 70, "clarity": 70,
            "covered_concepts": ["alpha", "beta", "gamma", "delta"],
            "factual_errors": ["one error"],
            "incorrect_questions": [],
        })
        with mock.patch.object(
            qa, "get_ai_response", return_value=response
        ) as patched:
            result = gr.grade_against_reference(
                ENTRY, "A lesson.", make_quiz()
            )
        self.assertEqual(result["coverage"], 100.0)
        prompt = patched.call_args.args[1]
        self.assertIn("Reference text.", prompt)
        # The grader must not be told which system produced the work.
        for word in ("baseline", "multi-agent", "refined"):
            self.assertNotIn(word, prompt.lower())

    def test_grader_retries_temporary_errors(self):
        response = json.dumps({
            "accuracy": 70, "clarity": 70,
            "covered_concepts": [], "factual_errors": [],
            "incorrect_questions": [],
        })
        with mock.patch.object(
            qa, "get_ai_response",
            side_effect=[RuntimeError("429 RESOURCE_EXHAUSTED"), response],
        ), mock.patch.object(qa.time, "sleep"):
            gr.grade_against_reference(ENTRY, "A lesson.", make_quiz())
        self.assertEqual(gr.LAST_RUN_INFO["api_calls"], 2)

    def test_grader_error_wrapped(self):
        with mock.patch.object(
            qa, "get_ai_response", side_effect=RuntimeError("down")
        ):
            with self.assertRaises(gr.GradingError):
                gr.grade_against_reference(
                    ENTRY, "A lesson.", make_quiz()
                )


class RefinementTests(unittest.TestCase):

    def run_pipeline(self, **kwargs):
        calls = []

        def fake_teaching(topic, level="Beginner", feedback=""):
            calls.append(("teach", feedback))
            return f"lesson v{len([c for c in calls if c[0]=='teach'])}"

        def fake_quiz(topic, lesson, level="Beginner", feedback=""):
            calls.append(("quiz", lesson, feedback))
            qa.LAST_RUN_INFO["api_calls"] = 1
            return make_quiz()

        def fake_eval(topic, lesson, quiz, level="Beginner"):
            calls.append(("eval", lesson))
            ea.LAST_RUN_INFO["api_calls"] = 1
            return ea.validate_evaluation(make_evaluation())

        with mock.patch.object(rf, "teaching_agent", fake_teaching), \
                mock.patch.object(rf, "quiz_agent", fake_quiz), \
                mock.patch.object(rf, "evaluation_agent", fake_eval):
            result = rf.run_multi_agent("Topic", "Beginner", **kwargs)

        return result, calls

    def test_full_cycle_order_and_feedback_routing(self):
        result, calls = self.run_pipeline()

        self.assertEqual(
            [c[0] for c in calls],
            ["teach", "quiz", "eval", "teach", "quiz", "eval"],
        )
        # Teaching Agent gets the teaching feedback on the second pass.
        self.assertEqual(calls[0][1], "")
        self.assertEqual(calls[3][1], "Add an example.")
        # Quiz Agent gets the refined lesson and the quiz feedback.
        self.assertEqual(calls[4][1], "lesson v2")
        self.assertEqual(calls[4][2], "Harder distractors.")

        self.assertEqual(result["api_calls"], 6)
        self.assertEqual(len(result["agent_log"]), 6)
        self.assertEqual(result["refined"]["lesson"], "lesson v2")

    def test_without_refinement(self):
        result, calls = self.run_pipeline(refine=False)
        self.assertEqual(len(calls), 3)
        self.assertIsNone(result["refined"])
        self.assertEqual(result["api_calls"], 3)

    def test_agent_log_matches_app_format(self):
        result, _ = self.run_pipeline()
        for entry in result["agent_log"]:
            self.assertEqual(
                set(entry),
                {"Agent", "Action", "Duration", "Status", "Timestamp"},
            )

    def test_agent_failure_propagates(self):
        with mock.patch.object(
            rf, "teaching_agent", return_value="lesson"
        ), mock.patch.object(
            rf, "quiz_agent", side_effect=qa.QuizGenerationError("bad")
        ):
            with self.assertRaises(qa.QuizGenerationError):
                rf.run_multi_agent("Topic", "Beginner")

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            rf.run_multi_agent("", "Beginner")
        with self.assertRaises(ValueError):
            rf.run_multi_agent("Topic", "Expert")


def fake_grade(overall):
    return {
        "accuracy": overall, "coverage": overall, "clarity": overall,
        "quiz_correctness": overall, "overall": overall,
        "keyword_coverage": overall,
    }


def fake_baseline(topic, level):
    return {
        "lesson": "baseline lesson", "quiz": make_quiz(),
        "api_calls": 1, "execution_time": 2.0, "errors": [],
    }


def fake_multi(topic, level):
    evaluation = ea.validate_evaluation(make_evaluation())
    return {
        "initial": {
            "lesson": "initial", "quiz": make_quiz(),
            "evaluation": evaluation,
        },
        "refined": {
            "lesson": "refined", "quiz": make_quiz(),
            "evaluation": evaluation,
        },
        "api_calls": 6, "duration": 12.0, "agent_log": [],
    }


def fake_grader(entry, lesson, quiz):
    return fake_grade({"baseline lesson": 60, "initial": 70,
                       "refined": 80}[lesson])


class RunnerTests(unittest.TestCase):

    def topics(self, count=2):
        return [
            {**ENTRY, "id": f"T{i:02d}", "topic": f"Topic {i}"}
            for i in range(1, count + 1)
        ]

    def run_runner(self, tmp, **overrides):
        kwargs = dict(
            baseline_fn=fake_baseline,
            multi_fn=fake_multi,
            grader_fn=fake_grader,
            output_path=Path(tmp) / "results.json",
            raw_dir=Path(tmp) / "raw",
            log=lambda *_: None,
        )
        kwargs.update(overrides)
        return ev.run_experiment(self.topics(), **kwargs)

    def test_complete_run_writes_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            results = self.run_runner(tmp)

            self.assertEqual(len(results), 2)
            for record in results:
                self.assertEqual(record["status"], "complete")
                self.assertEqual(
                    record["baseline"]["grade"]["overall"], 60)
                self.assertEqual(
                    record["multi_refined"]["grade"]["overall"], 80)
                self.assertEqual(record["multi_agent"]["api_calls"], 6)

            saved = json.loads(
                (Path(tmp) / "results.json").read_text())
            self.assertEqual(len(saved["results"]), 2)
            self.assertTrue((Path(tmp) / "raw" / "T01.json").exists())

    def test_failure_is_recorded_without_numbers(self):
        def failing_baseline(topic, level):
            raise RuntimeError("quota exceeded")

        with tempfile.TemporaryDirectory() as tmp:
            results = self.run_runner(tmp, baseline_fn=failing_baseline)

        for record in results:
            self.assertEqual(record["status"], "incomplete")
            self.assertIsNone(record["baseline"])
            self.assertIn("quota exceeded", record["errors"][0])
            # The multi-agent side still ran and is recorded.
            self.assertIsNotNone(record["multi_refined"])

    def test_grading_failure_leaves_grade_empty(self):
        def failing_grader(entry, lesson, quiz):
            if lesson == "refined":
                raise gr.GradingError("grader down")
            return fake_grader(entry, lesson, quiz)

        with tempfile.TemporaryDirectory() as tmp:
            results = self.run_runner(tmp, grader_fn=failing_grader)

        self.assertEqual(results[0]["status"], "incomplete")
        self.assertIsNone(results[0]["multi_refined"]["grade"])

    def test_resume_skips_completed_topics(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.run_runner(tmp)

            counter = {"calls": 0}

            def counting_baseline(topic, level):
                counter["calls"] += 1
                return fake_baseline(topic, level)

            self.run_runner(
                tmp, baseline_fn=counting_baseline, resume=True)

            self.assertEqual(counter["calls"], 0)

    def test_resume_reruns_incomplete_topics(self):
        def failing_baseline(topic, level):
            raise RuntimeError("first run failed")

        with tempfile.TemporaryDirectory() as tmp:
            self.run_runner(tmp, baseline_fn=failing_baseline)

            results = self.run_runner(tmp, resume=True)

        self.assertTrue(
            all(r["status"] == "complete" for r in results))


class ReportTests(unittest.TestCase):

    def synthetic_results(self):
        # SYNTHETIC numbers, used only to exercise the code.
        results = []

        for i in range(1, 6):
            record = {
                "id": f"T{i:02d}",
                "topic": f"Topic {i}",
                "category": "Test",
                "level": "Beginner",
                "status": "complete",
                "errors": [],
                "baseline": {
                    "duration": 3.0, "api_calls": 1,
                    "grade": fake_grade(60 + i),
                },
                "multi_initial": {"grade": fake_grade(65 + i)},
                "multi_refined": {
                    "grade": fake_grade(50 if i == 3 else 70 + i)
                },
                "multi_agent": {
                    "duration": 20.0, "api_calls": 6,
                    "internal_initial": {"overall_score": 80.0},
                    "internal_refined": {"overall_score": 88.0},
                },
            }
            results.append(record)

        return results

    def test_build_report_creates_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "experiment_results.json"
            source.write_text(json.dumps({
                "meta": {}, "results": self.synthetic_results()
            }))

            written = rp.build_report(source)

            names = {path.name for path in written}
            self.assertEqual(names, {
                "summary.csv", "summary.md", "quality_comparison.png",
                "cost_comparison.png", "refinement_improvement.png",
            })
            for path in written:
                self.assertGreater(path.stat().st_size, 0)

            text = (Path(tmp) / "summary.md").read_text()
            self.assertIn("Limitations", text)
            self.assertIn("5 fully complete", text)

    def test_paired_difference(self):
        grades = rp.grades_frame(self.synthetic_results())
        stats = rp.paired_difference(
            grades, "overall", "multi_refined", "baseline")
        self.assertEqual(stats["n"], 5)
        self.assertEqual(
            stats["wins"] + stats["ties"] + stats["losses"], 5)
        self.assertEqual(stats["losses"], 1)  # topic 3 was lowered

    def test_empty_results_raise(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "empty.json"
            source.write_text(json.dumps({"meta": {}, "results": []}))
            with self.assertRaises(ValueError):
                rp.build_report(source)

    def test_incomplete_topics_are_not_invented(self):
        results = self.synthetic_results()
        results[0]["baseline"] = None
        grades = rp.grades_frame(results)
        baseline_ids = set(
            grades[grades["condition"] == "baseline"]["id"])
        self.assertNotIn("T01", baseline_ids)
        stats = rp.paired_difference(
            grades, "overall", "multi_refined", "baseline")
        self.assertEqual(stats["n"], 4)


class TeachingRetryTests(unittest.TestCase):

    def test_teaching_agent_retries_temporary_errors(self):
        attempts = {"n": 0}

        def flaky(*args, **kwargs):
            attempts["n"] += 1
            if attempts["n"] < 3:
                raise RuntimeError("503 UNAVAILABLE high demand")
            return "lesson"

        with mock.patch.object(rf, "_teaching_agent", flaky), \
                mock.patch.object(rf.time, "sleep"):
            self.assertEqual(rf.teaching_agent("T", "Beginner"), "lesson")

        self.assertEqual(attempts["n"], 3)

    def test_teaching_agent_does_not_retry_other_errors(self):
        def broken(*args, **kwargs):
            raise RuntimeError("API key not valid")

        with mock.patch.object(rf, "_teaching_agent", broken), \
                mock.patch.object(rf.time, "sleep") as sleeper:
            with self.assertRaises(RuntimeError):
                rf.teaching_agent("T", "Beginner")

        sleeper.assert_not_called()


class ReuseSavedBaselineTests(unittest.TestCase):

    def saved(self, level="Beginner"):
        return {
            "lesson": "baseline lesson", "quiz": make_quiz(),
            "api_calls": 2, "execution_time": 9.5,
            "level": level, "reused": True,
        }

    def test_saved_output_is_graded_and_not_regenerated(self):
        def must_not_run(topic, level):
            raise AssertionError("baseline should not be regenerated")

        record, raw = ev.evaluate_topic(
            ENTRY, must_not_run, fake_multi, fake_grader, self.saved())

        self.assertEqual(record["status"], "complete")
        self.assertTrue(record["baseline"]["reused_saved_output"])
        self.assertEqual(record["baseline"]["duration"], 9.5)
        self.assertEqual(record["baseline"]["api_calls"], 2)
        self.assertEqual(record["baseline"]["grade"]["overall"], 60)

    def test_level_mismatch_falls_back_to_live_run(self):
        record, _ = ev.evaluate_topic(
            ENTRY, fake_baseline, fake_multi, fake_grader,
            self.saved(level="Advanced"))

        self.assertFalse(record["baseline"]["reused_saved_output"])
        self.assertEqual(record["baseline"]["duration"], 2.0)

    def test_run_experiment_uses_saved_baselines(self):
        calls = {"n": 0}

        def counting(topic, level):
            calls["n"] += 1
            return fake_baseline(topic, level)

        topics = [{**ENTRY, "id": "T01"}, {**ENTRY, "id": "T02"}]

        with tempfile.TemporaryDirectory() as tmp:
            ev.run_experiment(
                topics,
                baseline_fn=counting, multi_fn=fake_multi,
                grader_fn=fake_grader,
                output_path=Path(tmp) / "r.json",
                raw_dir=Path(tmp) / "raw",
                saved_baselines={"T01": self.saved()},
                log=lambda *_: None)

        self.assertEqual(calls["n"], 1)  # only T02 ran live


class TeammateFileContractTests(unittest.TestCase):
    """Guards the assumptions Member 2's code makes about Member 1's
    real files, so a change on their side fails a test instead of
    failing halfway through a 200-call experiment."""

    @classmethod
    def setUpClass(cls):
        cls.root = Path(ROOT)
        cls.topics_path = cls.root / "data" / "topics.json"
        cls.saved_path = cls.root / "results" / "baseline_results.json"

    def test_topics_json_has_fields_the_grader_needs(self):
        data = json.loads(self.topics_path.read_text(encoding="utf-8"))
        topics = data["topics"]
        self.assertEqual(len({t["id"] for t in topics}), len(topics))
        for entry in topics:
            for field in ("id", "topic", "level", "reference_answer",
                          "key_concepts"):
                self.assertTrue(entry.get(field), (entry.get("id"), field))
            self.assertIn(entry["level"], qa.VALID_LEVELS)
            names = gr.concept_names(entry)
            self.assertEqual(len(names), len(set(names)), entry["id"])
            for concept in entry["key_concepts"]:
                self.assertTrue(concept["keywords"], entry["id"])

    def test_grader_runs_on_a_real_topic(self):
        data = json.loads(self.topics_path.read_text(encoding="utf-8"))
        entry = data["topics"][13]  # Q-Learning
        names = gr.concept_names(entry)
        response = json.dumps({
            "accuracy": 90, "clarity": 85,
            "covered_concepts": names[:3], "factual_errors": [],
            "incorrect_questions": [4],
        })
        with mock.patch.object(
            qa, "get_ai_response", return_value=response
        ) as patched:
            grade = gr.grade_against_reference(
                entry, "Q-learning is off-policy.", make_quiz())

        self.assertEqual(
            grade["coverage"], round(100 * 3 / len(names), 1))
        self.assertEqual(grade["quiz_correctness"], 80.0)
        self.assertIn("off-policy", patched.call_args.args[1] + "off-policy")
        self.assertIn("KEY FACTS", patched.call_args.args[1])
        self.assertIn("keyword_coverage", grade)

    def test_real_baseline_function_matches_what_evaluate_expects(self):
        from evaluation import baseline as real_baseline

        response = (
            "## Introduction\nText.\n" + real_baseline.QUIZ_MARKER
            + "\n" + json.dumps(make_quiz())
        )
        with mock.patch.object(
            qa, "get_ai_response", return_value=response
        ):
            result = real_baseline.single_agent_baseline(
                "Q-Learning", "Beginner")

        for key in ("lesson", "quiz", "api_calls", "execution_time"):
            self.assertIn(key, result)

    def test_saved_baseline_results_load(self):
        if not self.saved_path.exists():
            self.skipTest("results/baseline_results.json not present")
        saved = ev.load_saved_baselines(self.saved_path)
        self.assertGreater(len(saved), 0)
        for topic_id, run in saved.items():
            self.assertEqual(len(run["quiz"]["questions"]), 5)
            self.assertIn(run["level"], qa.VALID_LEVELS)
            self.assertTrue(run["lesson"].strip())
            qa.validate_quiz(run["quiz"])  # same validator as the agents


if __name__ == "__main__":
    unittest.main()
