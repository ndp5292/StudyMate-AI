
from config import get_ai_response


def teaching_agent(topic, level="Beginner", feedback=""):

    system_prompt = """
    You are the Teaching Agent in StudyMate AI,
    a collaborative multi-agent learning system.

    Your responsibilities are:
    1. Explain academic concepts clearly.
    2. Adapt explanations to the student's level.
    3. Provide relevant examples.
    4. Highlight important concepts.
    5. Address common misconceptions.
    6. Improve explanations using feedback
       from the Evaluation Agent.

    Make sure the information is accurate,
    structured, and easy to understand.
    """

    user_prompt = f"""
    Topic: {topic}
    Student level: {level}

    Create a study guide containing:
    1. Introduction
    2. Key concepts
    3. Detailed explanation
    4. Practical examples
    5. Common misconceptions
    6. Summary

    Evaluation Agent feedback:
    {feedback if feedback else "No feedback yet."}
    """

    return get_ai_response(system_prompt, user_prompt)
