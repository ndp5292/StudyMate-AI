"""
Independent, reference-based grader for the research comparison.

The Evaluation Agent's own scores are internal quality estimates used
for the feedback loop. For the single-agent vs. multi-agent comparison,
every configuration is instead graded by this module, which:

- uses the SAME rubric and prompt for every configuration,
- is BLIND to which system produced the materials,
- checks the materials against an independent reference answer and
  key-concept list from data/topics.json,
- computes coverage and quiz correctness in code from the grader's
  structured judgements, rather than asking for a free-form number.

Limitation (state this in the report): the grader is still a language
model, and it uses the same model family as the systems being graded.
Treat results as evidence, not ground truth; spot-check a sample by
hand.

Metrics (all 0-100):
    accuracy          grader score for factual correctness vs. reference
    coverage          % of reference key concepts the lesson covers
    clarity           grader score for organization and readability
    quiz_correctness  % of questions whose marked answer is correct
    overall           mean of the four above

Extra, model-independent metric (NOT part of overall):
    keyword_coverage  % of key concepts whose keywords appear in the
                      lesson, from evaluation/dataset.py
"""

from agents.evaluation_agent import format_quiz
from agents.quiz_agent import (
    call_with_backoff,
    extract_json_object,
    validate_quiz,
)
from evaluation.dataset import keyword_coverage


METRICS = ("accuracy", "coverage", "clarity", "quiz_correctness")

LAST_RUN_INFO = {"api_calls": 0, "errors": []}


class GradingError(RuntimeError):
    """Raised when the grader cannot produce a valid grade."""


SYSTEM_PROMPT = """
You are an impartial grader of educational materials.

You compare a study guide and quiz against a trusted reference answer
and a list of key concepts. Judge only what is in the materials. Be
strict and consistent: do not reward length or style, and mark a
concept as covered only if the study guide actually explains it.
Respond with a single JSON object only.
"""


def concept_names(entry):
    """Names of the key concepts.

    data/topics.json stores each concept as {"concept", "keywords"};
    plain strings are accepted too.
    """

    return [
        item["concept"] if isinstance(item, dict) else item
        for item in entry["key_concepts"]
    ]


def _build_user_prompt(entry, lesson, quiz, previous_error):

    concepts = "\n".join(f"- {name}" for name in concept_names(entry))

    facts = entry.get("key_facts") or []
    facts_block = (
        "\nKEY FACTS (each must be true; flag any the study guide "
        "contradicts):\n" + "\n".join(f"- {fact}" for fact in facts) + "\n"
        if facts else ""
    )

    prompt = f"""
Topic: {entry['topic']}
Student level: {entry['level']}

REFERENCE ANSWER (trusted):
{entry['reference_answer']}

KEY CONCEPTS (reference list):
{concepts}
{facts_block}
STUDY GUIDE TO GRADE:
{lesson}

QUIZ TO GRADE (each question lists its marked correct answer):
{format_quiz(quiz)}

Return a JSON object with:
- "accuracy": number 0-100. How factually correct is the study guide,
  judged against the reference and established knowledge? Deduct for
  every error or misleading statement.
- "clarity": number 0-100. How well organized and understandable is
  the study guide for a {entry['level']} student?
- "covered_concepts": the key concepts from the list above that the
  study guide clearly explains. Copy each one exactly as written in
  the list.
- "factual_errors": list of specific factual errors found in the
  study guide (empty list if none).
- "incorrect_questions": list of question numbers (1-5) whose marked
  correct answer is wrong, or where more than one option is correct,
  or where no option is correct (empty list if all are fine).

Return only valid JSON, with no text outside it.
"""

    if previous_error:
        prompt += f"""
Your previous response was rejected: {previous_error}
Fix this problem and return the complete JSON object again.
"""

    return prompt


def _score(value, label):

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a number from 0 to 100.")

    if not 0 <= value <= 100:
        raise ValueError(f"{label} must be between 0 and 100.")

    return round(float(value), 1)


def validate_grade(data, entry):
    """Validate a grader response and compute the final metrics."""

    if not isinstance(data, dict):
        raise ValueError("Grade must be a dictionary.")

    accuracy = _score(data.get("accuracy"), "accuracy")
    clarity = _score(data.get("clarity"), "clarity")

    covered = data.get("covered_concepts")

    if not isinstance(covered, list) or not all(
        isinstance(item, str) for item in covered
    ):
        raise ValueError("covered_concepts must be a list of strings.")

    names = concept_names(entry)

    lookup = {name.strip().lower(): name for name in names}

    matched = []

    for item in covered:
        canonical = lookup.get(item.strip().lower())

        if canonical and canonical not in matched:
            matched.append(canonical)

    errors = data.get("factual_errors")

    if not isinstance(errors, list) or not all(
        isinstance(item, str) for item in errors
    ):
        raise ValueError("factual_errors must be a list of strings.")

    incorrect = data.get("incorrect_questions")

    if (
        not isinstance(incorrect, list)
        or not all(
            isinstance(item, int)
            and not isinstance(item, bool)
            and 1 <= item <= 5
            for item in incorrect
        )
    ):
        raise ValueError(
            "incorrect_questions must be a list of numbers 1-5."
        )

    incorrect = sorted(set(incorrect))

    coverage = round(100 * len(matched) / len(names), 1)
    quiz_correctness = round(100 * (5 - len(incorrect)) / 5, 1)

    scores = {
        "accuracy": accuracy,
        "coverage": coverage,
        "clarity": clarity,
        "quiz_correctness": quiz_correctness
    }

    return {
        **scores,
        "overall": round(sum(scores.values()) / len(METRICS), 1),
        "covered_concepts": matched,
        "factual_errors": [e.strip() for e in errors if e.strip()],
        "incorrect_questions": incorrect
    }


def grade_against_reference(entry, lesson, quiz, *, max_attempts=2):
    """Grade a lesson and quiz against a topics.json entry.

    Args:
        entry: one item from data/topics.json ("topics" list).
        lesson: study guide text.
        quiz: quiz dictionary (validated here).

    Raises:
        ValueError: invalid inputs.
        GradingError: the model call failed or the response could not
            be validated within max_attempts.
    """

    for field in ("topic", "level", "key_concepts", "reference_answer"):
        if not entry.get(field):
            raise ValueError(f"entry is missing '{field}'.")

    if not isinstance(lesson, str) or not lesson.strip():
        raise ValueError("lesson must be a non-empty string.")

    quiz = validate_quiz(quiz)

    LAST_RUN_INFO["api_calls"] = 0
    LAST_RUN_INFO["errors"] = []

    def count_call():
        LAST_RUN_INFO["api_calls"] += 1

    previous_error = ""

    for _attempt in range(max(1, max_attempts)):

        try:
            response = call_with_backoff(
                SYSTEM_PROMPT,
                _build_user_prompt(
                    entry, lesson, quiz, previous_error
                ),
                on_call=count_call
            )

        except Exception as error:
            raise GradingError(
                f"Grader model call failed: {error}"
            ) from error

        try:
            grade = validate_grade(extract_json_object(response), entry)

        except ValueError as error:
            previous_error = str(error)
            LAST_RUN_INFO["errors"].append(previous_error)

        else:
            # Model-independent check, reported alongside the grade.
            grade["keyword_coverage"] = keyword_coverage(
                lesson, entry
            )["coverage"]

            return grade

    raise GradingError(
        f"Grader could not produce a valid grade after "
        f"{LAST_RUN_INFO['api_calls']} attempt(s). "
        f"Last problem: {previous_error}"
    )
