"""
Evaluation Agent for StudyMate AI.

Reviews a Teaching Agent lesson and a Quiz Agent quiz and returns
scores plus actionable feedback for both agents, following
docs/AGENT_INTERFACES.md.

Public API:
    evaluation_agent(topic, lesson, quiz, level="Beginner")
    validate_evaluation(data)   -> validated dict (raises ValueError)

Errors:
    EvaluationError is raised when the evaluation cannot be produced.

Note: these scores are the system's own internal quality estimates.
Final research comparisons use the independent, reference-based
grader in evaluation/grader.py.
"""

from agents.quiz_agent import (
    VALID_LEVELS,
    call_with_backoff,
    extract_json_object,
    validate_quiz,
)


SCORE_FIELDS = ("accuracy", "coverage", "clarity", "quiz_quality")

# Filled in after every call, same shape as agents.quiz_agent.
# "api_calls" counts every request, including backoff retries.
LAST_RUN_INFO = {"api_calls": 0, "errors": []}


class EvaluationError(RuntimeError):
    """Raised when the Evaluation Agent cannot produce a valid review."""


# ------------------------------------------------------------------
# Validation
# ------------------------------------------------------------------

def _score(value, label):

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a number from 0 to 100.")

    if not 0 <= value <= 100:
        raise ValueError(f"{label} must be between 0 and 100.")

    return round(float(value), 1)


def _text(value, label):

    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string.")

    return value.strip()


def _text_list(value, label):

    if not isinstance(value, list):
        raise ValueError(f"{label} must be a list of strings.")

    return [
        _text(item, f"{label} item {index}")
        for index, item in enumerate(value, start=1)
    ]


def validate_evaluation(data):
    """Validate the Evaluation Agent output and return a clean copy.

    The four scores must be numbers from 0 to 100. overall_score is
    always recomputed here as the mean of the four scores, whatever
    the model returned, so the arithmetic is guaranteed.
    """

    if not isinstance(data, dict):
        raise ValueError("Evaluation output must be a dictionary.")

    scores = {
        field: _score(data.get(field), field)
        for field in SCORE_FIELDS
    }

    overall = round(sum(scores.values()) / len(SCORE_FIELDS), 1)

    return {
        **scores,
        "overall_score": overall,
        "strengths": _text_list(data.get("strengths"), "strengths"),
        "weaknesses": _text_list(data.get("weaknesses"), "weaknesses"),
        "teaching_feedback": _text(
            data.get("teaching_feedback"), "teaching_feedback"
        ),
        "quiz_feedback": _text(
            data.get("quiz_feedback"), "quiz_feedback"
        )
    }


# ------------------------------------------------------------------
# Prompts
# ------------------------------------------------------------------

SYSTEM_PROMPT = """
You are the Evaluation Agent in StudyMate AI,
a collaborative multi-agent learning system.

You review a study guide written by the Teaching Agent and a quiz
written by the Quiz Agent, then give scores and actionable feedback.

Be a critical, honest reviewer. Do not inflate scores: reserve
90+ for work with no meaningful problems, and lower the score for
every factual error, missing core concept, unclear passage, or
flawed question you find. Respond with a single JSON object only.
"""

SCHEMA_EXAMPLE = """
{
  "accuracy": 0,
  "coverage": 0,
  "clarity": 0,
  "quiz_quality": 0,
  "strengths": ["..."],
  "weaknesses": ["..."],
  "teaching_feedback": "...",
  "quiz_feedback": "..."
}
"""


def format_quiz(quiz):
    """Render a quiz as plain text, marking the intended answer."""

    lines = []

    for number, item in enumerate(quiz["questions"], start=1):

        lines.append(f"Question {number}: {item['question']}")

        for index, option in enumerate(item["options"]):
            lines.append(f"  {index}. {option}")

        lines.append(
            f"  Marked correct answer: {item['correct_answer']}"
        )
        lines.append(f"  Explanation: {item['explanation']}")
        lines.append("")

    lines.append("Flashcards:")

    for number, card in enumerate(quiz["flashcards"], start=1):
        lines.append(
            f"  {number}. Front: {card['front']} | Back: {card['back']}"
        )

    return "\n".join(lines)


def _build_user_prompt(topic, lesson, quiz, level, previous_error):

    prompt = f"""
Topic: {topic}
Student level: {level}

STUDY GUIDE:
{lesson}

QUIZ AND FLASHCARDS:
{format_quiz(quiz)}

Evaluate the materials. Score each from 0 to 100:
- accuracy: is the study guide factually correct?
- coverage: does it cover the essential concepts of the topic
  for a {level} student?
- clarity: is it well organized and easy to understand?
- quiz_quality: is each marked answer actually correct, are the
  distractors plausible, and does the quiz match the study guide
  and the student level?

Also provide:
- "strengths": list of specific strengths.
- "weaknesses": list of specific weaknesses, naming any factual
  errors, missing concepts, or flawed quiz questions.
- "teaching_feedback": concrete, actionable instructions the
  Teaching Agent can follow to improve the study guide.
- "quiz_feedback": concrete, actionable instructions the Quiz Agent
  can follow to improve the quiz.

Return only valid JSON in this shape, with no text outside it:
{SCHEMA_EXAMPLE}
"""

    if previous_error:
        prompt += f"""
Your previous response was rejected: {previous_error}
Fix this problem and return the complete JSON object again.
"""

    return prompt


# ------------------------------------------------------------------
# Agent
# ------------------------------------------------------------------

def evaluation_agent(
    topic,
    lesson,
    quiz,
    level="Beginner",
    *,
    max_attempts=2
):
    """Evaluate a lesson and quiz; return a validated dictionary.

    Args:
        topic: study topic.
        lesson: study guide from the Teaching Agent.
        quiz: dictionary from the Quiz Agent.
        level: Beginner, Intermediate, or Advanced.
        max_attempts: model calls allowed when the response is
            malformed (each retry tells the model what was wrong).

    Returns:
        {"accuracy", "coverage", "clarity", "quiz_quality",
         "overall_score" (mean of the four), "strengths",
         "weaknesses", "teaching_feedback", "quiz_feedback"}

    Raises:
        ValueError: invalid inputs.
        EvaluationError: the model call failed or the response could
            not be validated within max_attempts.
    """

    if not isinstance(topic, str) or not topic.strip():
        raise ValueError("topic must be a non-empty string.")

    if not isinstance(lesson, str) or not lesson.strip():
        raise ValueError("lesson must be a non-empty string.")

    if level not in VALID_LEVELS:
        raise ValueError(
            f"level must be one of {', '.join(VALID_LEVELS)}."
        )

    quiz = validate_quiz(quiz)

    LAST_RUN_INFO["api_calls"] = 0
    LAST_RUN_INFO["errors"] = []

    def count_call():
        LAST_RUN_INFO["api_calls"] += 1

    previous_error = ""

    for _attempt in range(max(1, max_attempts)):

        user_prompt = _build_user_prompt(
            topic.strip(), lesson, quiz, level, previous_error
        )

        try:
            # Waits and retries on temporary errors (429 / 503);
            # anything else, such as a bad API key, raises at once.
            response = call_with_backoff(
                SYSTEM_PROMPT, user_prompt, on_call=count_call
            )

        except Exception as error:
            raise EvaluationError(
                f"Evaluation Agent model call failed: {error}"
            ) from error

        try:
            return validate_evaluation(extract_json_object(response))

        except ValueError as error:
            previous_error = str(error)
            LAST_RUN_INFO["errors"].append(previous_error)

    raise EvaluationError(
        f"Evaluation Agent could not produce a valid review after "
        f"{LAST_RUN_INFO['api_calls']} attempt(s). "
        f"Last problem: {previous_error}"
    )
