"""
Multi-agent pipeline for StudyMate AI.

Teaching -> Quiz -> Evaluation -> one refinement cycle
(Teaching -> Quiz -> Evaluation), as in docs/AGENT_INTERFACES.md.

If a later agent fails, the pipeline keeps what it already has and
records the problem in result["errors"]. Only a failure of the first
lesson raises, because there is nothing to show without it.
"""

import time

from agents import evaluation_agent as evaluation_module
from agents import quiz_agent as quiz_module
from agents.teaching_agent import teaching_agent


def run_pipeline(topic, level="Beginner", on_step=None):
    """
    Returns:
        {"topic", "level",
         "original": {"lesson", "quiz", "evaluation"},
         "refined":  same shape, or None if refinement did not finish,
         "final":    refined if available, otherwise original,
         "steps":    [{"agent", "action", "duration", "status"}],
         "errors":   [str], "api_calls": int, "execution_time": float}
    quiz and evaluation are None when that agent failed.
    """
    if not isinstance(topic, str) or not topic.strip():
        raise ValueError("topic must be a non-empty string.")
    if level not in quiz_module.VALID_LEVELS:
        raise ValueError(f"Unknown level: {level}")

    topic = topic.strip()
    start = time.perf_counter()
    steps, errors = [], []
    calls = {"total": 0}

    def count_call():
        calls["total"] += 1

    def teach(feedback):
        # The Teaching Agent has no retry of its own, so add it here.
        for wait in quiz_module.BACKOFF_SECONDS + (None,):
            count_call()
            try:
                lesson = teaching_agent(topic, level, feedback)
            except Exception as error:
                if wait is None or not quiz_module.is_transient(error):
                    raise
                time.sleep(wait)
                continue
            if not lesson or not lesson.strip():
                raise ValueError("Teaching Agent returned an empty lesson.")
            return lesson

    def run_step(agent, action, work, info=None):
        if on_step:
            on_step(f"{agent}: {action}...")
        if info is not None:
            info["api_calls"] = 0
        began = time.perf_counter()
        status = "Completed"
        try:
            return work()
        except Exception as error:
            status = "Failed"
            errors.append(f"{agent} ({action}): {error}")
            return None
        finally:
            if info is not None:
                calls["total"] += info["api_calls"]
            steps.append({
                "agent": agent,
                "action": action,
                "duration": round(time.perf_counter() - began, 2),
                "status": status,
            })

    def quiz_for(lesson, feedback, action):
        return run_step(
            "Quiz Agent", action,
            lambda: quiz_module.quiz_agent(topic, lesson, level, feedback),
            quiz_module.LAST_RUN_INFO,
        )

    def review(lesson, quiz, action):
        return run_step(
            "Evaluation Agent", action,
            lambda: evaluation_module.evaluation_agent(
                topic, lesson, quiz, level),
            evaluation_module.LAST_RUN_INFO,
        )

    # Round 1
    lesson = run_step("Teaching Agent", "writing study guide",
                      lambda: teach(""))
    if lesson is None:
        raise RuntimeError(errors[-1])

    quiz = quiz_for(lesson, "", "writing quiz and flashcards")
    evaluation = review(lesson, quiz, "reviewing materials") if quiz else None
    original = {"lesson": lesson, "quiz": quiz, "evaluation": evaluation}

    # Round 2: one refinement cycle, only if there is feedback to act on
    refined = None
    if evaluation:
        new_lesson = run_step(
            "Teaching Agent", "refining study guide",
            lambda: teach(evaluation["teaching_feedback"]))
        new_quiz = (quiz_for(new_lesson, evaluation["quiz_feedback"],
                             "refining quiz") if new_lesson else None)
        if new_quiz:
            refined = {
                "lesson": new_lesson,
                "quiz": new_quiz,
                "evaluation": review(new_lesson, new_quiz,
                                     "reviewing refined materials"),
            }

    return {
        "topic": topic,
        "level": level,
        "original": original,
        "refined": refined,
        "final": refined or original,
        "steps": steps,
        "errors": errors,
        "api_calls": calls["total"],
        "execution_time": round(time.perf_counter() - start, 3),
    }
