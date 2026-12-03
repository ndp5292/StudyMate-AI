"""
Multi-agent pipeline with one feedback and refinement cycle.

Implements the execution pipeline in docs/AGENT_INTERFACES.md:

    1. Teaching Agent writes an initial lesson.
    2. Quiz Agent writes questions and flashcards.
    3. Evaluation Agent reviews both.
    4. Teaching Agent rewrites the lesson using the feedback.
    5. Quiz Agent rewrites the quiz from the refined lesson + feedback.
    6. Evaluation Agent reviews the refined materials.

Used by the experiment runner (evaluation/evaluate.py) and reusable by
the website integration (app.py / main.py).

The returned "agent_log" uses the same keys as st.session_state
.agent_logs in app.py (Agent, Action, Duration, Status, Timestamp).
"""

import time
from datetime import datetime

from agents import evaluation_agent as evaluation_module
from agents import quiz_agent as quiz_module
from agents.evaluation_agent import evaluation_agent
from agents.quiz_agent import VALID_LEVELS, quiz_agent
from agents.teaching_agent import teaching_agent as _teaching_agent


def teaching_agent(*args, **kwargs):
    """Teaching Agent with the same wait-and-retry the other agents use.

    agents/teaching_agent.py calls the API directly, so a temporary
    503 (high demand) or 429 (rate limit) would otherwise end the whole
    topic. Other errors are raised immediately.
    """

    for wait in quiz_module.BACKOFF_SECONDS + (None,):
        try:
            return _teaching_agent(*args, **kwargs)
        except Exception as error:
            if wait is None or not quiz_module.is_transient(error):
                raise
            print(f"    API busy ({str(error)[:60]}...), "
                  f"retrying in {wait}s")
            time.sleep(wait)


def run_multi_agent(topic, level="Beginner", *, refine=True):
    """Run the multi-agent pipeline and return all intermediate results.

    Args:
        topic: study topic.
        level: Beginner, Intermediate, or Advanced.
        refine: if False, stop after the first evaluation (one pass,
            no feedback cycle).

    Returns:
        {
            "topic", "level",
            "initial": {"lesson", "quiz", "evaluation"},
            "refined": {"lesson", "quiz", "evaluation"} or None,
            "api_calls": int,   # model calls made by the three agents
            "duration": float,  # total seconds
            "agent_log": [ {Agent, Action, Duration, Status, Timestamp} ]
        }

    Any agent failure propagates (QuizGenerationError,
    EvaluationError, or the API error); callers decide how to record
    it. Nothing is substituted for a failed step.
    """

    if not isinstance(topic, str) or not topic.strip():
        raise ValueError("topic must be a non-empty string.")

    if level not in VALID_LEVELS:
        raise ValueError(
            f"level must be one of {', '.join(VALID_LEVELS)}."
        )

    topic = topic.strip()
    state = {"api_calls": 0}
    agent_log = []
    pipeline_start = time.perf_counter()

    def step(agent_name, action, call, calls_made):
        """Run one agent call, time it, log it, count its API calls."""

        started = time.perf_counter()
        result = call()
        elapsed = time.perf_counter() - started

        state["api_calls"] += calls_made()

        agent_log.append({
            "Agent": agent_name,
            "Action": action,
            "Duration": round(elapsed, 2),
            "Status": "Completed",
            "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })

        return result

    teaching_calls = lambda: 1  # teaching_agent makes exactly one call
    quiz_calls = lambda: quiz_module.LAST_RUN_INFO["api_calls"]
    evaluation_calls = lambda: evaluation_module.LAST_RUN_INFO["api_calls"]

    # Initial generation and review.
    lesson_1 = step(
        "Teaching Agent", "Generated study guide",
        lambda: teaching_agent(topic, level), teaching_calls
    )

    if not lesson_1 or not lesson_1.strip():
        raise ValueError("Teaching Agent returned an empty lesson.")

    quiz_1 = step(
        "Quiz Agent", "Generated quiz and flashcards",
        lambda: quiz_agent(topic, lesson_1, level), quiz_calls
    )

    evaluation_1 = step(
        "Evaluation Agent", "Reviewed lesson and quiz",
        lambda: evaluation_agent(topic, lesson_1, quiz_1, level),
        evaluation_calls
    )

    result = {
        "topic": topic,
        "level": level,
        "initial": {
            "lesson": lesson_1,
            "quiz": quiz_1,
            "evaluation": evaluation_1
        },
        "refined": None
    }

    if refine:

        # Feedback loop: both agents receive the Evaluation Agent's
        # feedback; the Quiz Agent also gets the refined lesson.
        lesson_2 = step(
            "Teaching Agent", "Refined study guide with feedback",
            lambda: teaching_agent(
                topic, level, evaluation_1["teaching_feedback"]
            ),
            teaching_calls
        )

        if not lesson_2 or not lesson_2.strip():
            raise ValueError("Teaching Agent returned an empty lesson.")

        quiz_2 = step(
            "Quiz Agent", "Refined quiz and flashcards",
            lambda: quiz_agent(
                topic, lesson_2, level, evaluation_1["quiz_feedback"]
            ),
            quiz_calls
        )

        evaluation_2 = step(
            "Evaluation Agent", "Reviewed refined materials",
            lambda: evaluation_agent(topic, lesson_2, quiz_2, level),
            evaluation_calls
        )

        result["refined"] = {
            "lesson": lesson_2,
            "quiz": quiz_2,
            "evaluation": evaluation_2
        }

    result["api_calls"] = state["api_calls"]
    result["duration"] = round(time.perf_counter() - pipeline_start, 2)
    result["agent_log"] = agent_log

    return result