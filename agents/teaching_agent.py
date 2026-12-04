import re
from config import get_ai_response


def teaching_agent(topic, level="Beginner", feedback=""):
    system_prompt = """
    You are the Teaching Agent for StudyMate AI,
    a premium interactive academic learning platform.

    Create accurate, engaging and visually structured
    educational content.

    Formatting requirements:
    - Never use emojis or decorative symbols.
    - Use exactly six main sections with H3 headings.
    - Use H4 headings for subsections.
    - Keep paragraphs short and readable.
    - Highlight important terminology using bold text.
    - Use comparison tables where appropriate.
    - Use practical examples and analogies.
    - Use LaTeX for mathematical expressions.
    - Avoid unnecessary repetition.
    - Do not use horizontal separators.
    - Maintain a professional academic tone.
    - Adapt the complexity to the learning level.
    """

    user_prompt = f"""
    Topic: {topic}
    Learning level: {level}

    Create the following six learning modules:

    ### 01. Overview
    Introduce the topic and explain why it matters.

    ### 02. Core Concepts
    Explain essential terminology and foundations.

    ### 03. How It Works
    Explain the process step by step.

    ### 04. Real-World Applications
    Provide meaningful practical examples.

    ### 05. Common Misconceptions
    Identify and correct common misunderstandings.

    ### 06. Key Takeaways
    Summarize the most important learning points.

    Evaluation feedback:
    {feedback if feedback else "No feedback yet."}

    Incorporate relevant feedback.
    Return only professionally formatted Markdown.
    """

    response = get_ai_response(
        system_prompt,
        user_prompt
    )

    if not response or not response.strip():
        raise ValueError("Empty study guide response.")

    emoji_pattern = re.compile(
        "["
        "\U0001F300-\U0001F6FF"
        "\U0001F900-\U0001FAFF"
        "\U0001F1E6-\U0001F1FF"
        "\uFE0F"
        "]+"
    )

    return emoji_pattern.sub("", response).strip()