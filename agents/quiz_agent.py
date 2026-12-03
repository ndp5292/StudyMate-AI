"""
Quiz Agent (Agent 02, "The Challenger").

Generates five multiple-choice questions and five flashcards from the
Teaching Agent's study guide, following the contract in
docs/AGENT_INTERFACES.md.

Public API:
    quiz_agent(topic, lesson, level="Beginner", feedback="") -> dict

Helpers reused by evaluation/baseline.py:
    extract_json_object(text) -> dict
    validate_quiz(data) -> dict
    balance_answer_positions(quiz, seed) -> dict
"""

import json
import random
import re
import time

from config import get_ai_response


NUM_QUESTIONS = 5
NUM_OPTIONS = 4
NUM_FLASHCARDS = 5
MAX_ATTEMPTS = 3

VALID_LEVELS = ("Beginner", "Intermediate", "Advanced")

# Filled in after every call so the pipeline and experiments can count
# API calls (retries included) without changing the agreed signature.
LAST_RUN_INFO = {"api_calls": 0, "errors": []}


class QuizGenerationError(RuntimeError):
    """Raised when the Quiz Agent cannot produce a valid quiz."""


LEVEL_GUIDANCE = {
    "Beginner": (
        "Test definitions and core ideas. Use plain language and "
        "concrete, everyday examples. Avoid trick questions."
    ),
    "Intermediate": (
        "Mix recall with application: ask the student to apply a "
        "concept to a short scenario or compare two related ideas."
    ),
    "Advanced": (
        "Focus on analysis and edge cases: trade-offs, why a method "
        "fails in a given situation, or reasoning about a short "
        "worked example. Distractors should be plausible to someone "
        "with partial understanding."
    ),
}


SYSTEM_PROMPT = """
You are the Quiz Agent in StudyMate AI, a collaborative multi-agent
learning system.

Your responsibilities are:
1. Write multiple-choice questions that check real understanding of
   the study guide, not trivia.
2. Write flashcards for active recall of the most important concepts.
3. Match the student's difficulty level.
4. Make every question have exactly one correct answer.
5. Improve your quiz using feedback from the Evaluation Agent.

Rules for questions:
- Each question has exactly 4 options and exactly one correct option.
- Distractors must be plausible but clearly wrong to someone who
  understands the material.
- Do not use "All of the above" or "None of the above".
- Keep all four options similar in length and level of detail. The
  correct option must not be noticeably longer or more specific than
  the distractors, since that gives the answer away.
- Explanations must say why the correct option is right. Do not refer
  to options by letter or position (no "Option A", "the first one"),
  because option order may be shuffled.
- Cover different concepts; do not ask the same thing twice.
- Base questions on the study guide. Do not test content that is
  absent from it unless the feedback asks for it.

You must respond with a single JSON object and nothing else:
no Markdown, no code fences, no commentary.
"""


OUTPUT_SCHEMA = """
{
  "questions": [
    {
      "question": "string",
      "options": ["string", "string", "string", "string"],
      "correct_answer": 0,
      "explanation": "string"
    }
  ],
  "flashcards": [
    {"front": "string", "back": "string"}
  ]
}
"""


def build_user_prompt(topic, lesson, level, feedback, previous_error=""):
    guidance = LEVEL_GUIDANCE.get(level, LEVEL_GUIDANCE["Beginner"])

    prompt = f"""
Topic: {topic}
Student level: {level}
Level guidance: {guidance}

Study guide from the Teaching Agent:
<<<STUDY_GUIDE
{lesson}
STUDY_GUIDE>>>

Evaluation Agent feedback on the previous quiz:
{feedback if feedback else "No feedback yet."}

Create exactly {NUM_QUESTIONS} multiple-choice questions and exactly
{NUM_FLASHCARDS} flashcards.
- "correct_answer" is the zero-based index (0 to 3) of the correct option.
- Flashcard "front" is a short question or term; "back" is a concise
  answer of one or two sentences.

Return JSON with exactly this structure:
{OUTPUT_SCHEMA}
"""

    if previous_error:
        prompt += f"""
Your previous response was rejected for this reason:
{previous_error}
Fix the problem and return only the corrected JSON object.
"""

    return prompt


# ----------------------------------------------------------------------
# Parsing and validation
# ----------------------------------------------------------------------

def extract_json_object(text):
    """
    Pull the first JSON object out of a model response.

    Handles plain JSON, JSON wrapped in ```json fences, and JSON with
    stray text before or after it.
    """
    if text is None or not str(text).strip():
        raise ValueError("The model returned an empty response.")

    text = str(text).strip()

    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fenced:
        text = fenced.group(1).strip()

    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass

    # Fall back to the outermost {...} span.
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("No JSON object found in the model response.")

    try:
        data = json.loads(text[start:end + 1])
    except json.JSONDecodeError as error:
        raise ValueError(f"Response is not valid JSON: {error}") from error

    if not isinstance(data, dict):
        raise ValueError("Top-level JSON value must be an object.")

    return data


def _clean_text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"'{field}' must be a non-empty string.")
    return value.strip()


def _clean_index(value, field):
    # Accept "2" or 2.0 from the model, but nothing ambiguous.
    if isinstance(value, bool):
        raise ValueError(f"'{field}' must be an integer from 0 to 3.")
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value.strip())
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if not isinstance(value, int) or not 0 <= value < NUM_OPTIONS:
        raise ValueError(f"'{field}' must be an integer from 0 to 3.")
    return value


def validate_quiz(data):
    """
    Check a quiz dictionary against the agreed interface and return a
    cleaned copy. Raises ValueError describing the first problem found.
    """
    if not isinstance(data, dict):
        raise ValueError("Quiz output must be a dictionary.")

    questions = data.get("questions")
    flashcards = data.get("flashcards")

    if not isinstance(questions, list):
        raise ValueError("'questions' must be a list.")
    if not isinstance(flashcards, list):
        raise ValueError("'flashcards' must be a list.")

    if len(questions) != NUM_QUESTIONS:
        raise ValueError(
            f"Expected {NUM_QUESTIONS} questions, got {len(questions)}."
        )
    if len(flashcards) != NUM_FLASHCARDS:
        raise ValueError(
            f"Expected {NUM_FLASHCARDS} flashcards, got {len(flashcards)}."
        )

    clean_questions = []
    seen_questions = set()

    for i, item in enumerate(questions, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Question {i} must be an object.")

        question = _clean_text(item.get("question"), f"questions[{i}].question")
        options = item.get("options")

        if not isinstance(options, list) or len(options) != NUM_OPTIONS:
            raise ValueError(
                f"Question {i} must have exactly {NUM_OPTIONS} options."
            )

        options = [
            _clean_text(opt, f"questions[{i}].options") for opt in options
        ]

        if len({opt.lower() for opt in options}) != NUM_OPTIONS:
            raise ValueError(f"Question {i} has duplicate options.")

        key = question.lower()
        if key in seen_questions:
            raise ValueError(f"Question {i} duplicates an earlier question.")
        seen_questions.add(key)

        clean_questions.append({
            "question": question,
            "options": options,
            "correct_answer": _clean_index(
                item.get("correct_answer"), f"questions[{i}].correct_answer"
            ),
            "explanation": _clean_text(
                item.get("explanation"), f"questions[{i}].explanation"
            ),
        })

    clean_flashcards = []

    for i, card in enumerate(flashcards, start=1):
        if not isinstance(card, dict):
            raise ValueError(f"Flashcard {i} must be an object.")
        clean_flashcards.append({
            "front": _clean_text(card.get("front"), f"flashcards[{i}].front"),
            "back": _clean_text(card.get("back"), f"flashcards[{i}].back"),
        })

    return {"questions": clean_questions, "flashcards": clean_flashcards}


def balance_answer_positions(quiz, seed):
    """
    Shuffle each question's options so the correct answer is not always
    in the same slot (LLMs tend to favour the first option). Uses a
    fixed seed so the same topic and level give the same order, which
    keeps experiments reproducible.
    """
    rng = random.Random(seed)

    for item in quiz["questions"]:
        correct_text = item["options"][item["correct_answer"]]
        options = item["options"][:]
        rng.shuffle(options)
        item["options"] = options
        item["correct_answer"] = options.index(correct_text)

    return quiz


# ----------------------------------------------------------------------
# API calls with backoff for temporary errors
# ----------------------------------------------------------------------

TRANSIENT_MARKERS = (
    "503", "429", "500", "UNAVAILABLE", "RESOURCE_EXHAUSTED",
    "overloaded", "high demand", "timed out", "timeout",
)
BACKOFF_SECONDS = (5, 15, 30)


def is_transient(error):
    text = str(error)
    return any(m.lower() in text.lower() for m in TRANSIENT_MARKERS)


def call_with_backoff(system_prompt, user_prompt, on_call=None):
    """
    Call get_ai_response, waiting and retrying when the API is
    temporarily busy (503 high demand, 429 rate limit). Other errors,
    such as a missing or invalid API key, are raised immediately.
    on_call() is invoked once per request so callers can count calls.
    """
    for wait in BACKOFF_SECONDS + (None,):
        if on_call:
            on_call()
        try:
            return get_ai_response(system_prompt, user_prompt)
        except Exception as error:
            if wait is None or not is_transient(error):
                raise
            print(f"    API busy ({str(error)[:60]}...), "
                  f"retrying in {wait}s")
            time.sleep(wait)


def _count_call():
    LAST_RUN_INFO["api_calls"] += 1


# ----------------------------------------------------------------------
# Agent
# ----------------------------------------------------------------------

def quiz_agent(topic, lesson, level="Beginner", feedback=""):
    """
    Generate a validated quiz and flashcard set.

    Returns:
        {"questions": [...5 items...], "flashcards": [...5 items...]}

    Raises:
        ValueError for bad inputs.
        QuizGenerationError if no valid quiz is produced after retries.
    """
    if not isinstance(topic, str) or not topic.strip():
        raise ValueError("Quiz Agent: 'topic' must be a non-empty string.")
    if not isinstance(lesson, str) or not lesson.strip():
        raise ValueError(
            "Quiz Agent: 'lesson' is empty. Run the Teaching Agent first."
        )
    if level not in VALID_LEVELS:
        raise ValueError(
            f"Quiz Agent: 'level' must be one of {', '.join(VALID_LEVELS)}."
        )

    topic = topic.strip()
    LAST_RUN_INFO["api_calls"] = 0
    LAST_RUN_INFO["errors"] = []

    previous_error = ""

    for _ in range(MAX_ATTEMPTS):
        user_prompt = build_user_prompt(
            topic, lesson, level, feedback, previous_error
        )

        response = call_with_backoff(
            SYSTEM_PROMPT, user_prompt, on_call=_count_call
        )

        try:
            quiz = validate_quiz(extract_json_object(response))
        except ValueError as error:
            previous_error = str(error)
            LAST_RUN_INFO["errors"].append(previous_error)
            continue

        return balance_answer_positions(quiz, seed=f"{topic}|{level}")

    raise QuizGenerationError(
        f"Quiz Agent failed to produce a valid quiz after {MAX_ATTEMPTS} "
        f"attempts. Last problem: {previous_error}"
    )


# Manual test with a real API key, from the repo root:
#   python -m agents.quiz_agent "Gradient Descent" Intermediate
if __name__ == "__main__":
    import sys
    import time

    from agents.teaching_agent import teaching_agent

    topic_arg = sys.argv[1] if len(sys.argv) > 1 else "Gradient Descent"
    level_arg = sys.argv[2] if len(sys.argv) > 2 else "Beginner"

    start = time.perf_counter()
    print(f"[Teaching Agent] {topic_arg} ({level_arg})...")
    lesson_text = teaching_agent(topic_arg, level_arg)
    print("[Quiz Agent] Generating quiz and flashcards...")
    result = quiz_agent(topic_arg, lesson_text, level_arg)

    for n, q in enumerate(result["questions"], start=1):
        print(f"\nQ{n}. {q['question']}")
        for idx, opt in enumerate(q["options"]):
            mark = "*" if idx == q["correct_answer"] else " "
            print(f"  {mark} {'ABCD'[idx]}. {opt}")
        print(f"  Why: {q['explanation']}")

    print("\nFlashcards:")
    for card in result["flashcards"]:
        print(f"  - {card['front']}  ->  {card['back']}")

    print(f"\nQuiz Agent API calls: {LAST_RUN_INFO['api_calls']} | "
          f"total time {time.perf_counter() - start:.1f}s")
