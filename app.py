import base64
import json
import re
import time
from pathlib import Path
from datetime import datetime
from html import escape

import streamlit as st
import pandas as pd
import plotly.express as px

from agents.teaching_agent import teaching_agent
from agents.quiz_agent import quiz_agent

try:
    from agents.evaluation_agent import evaluation_agent
except ImportError:
    evaluation_agent = None


st.set_page_config(
    page_title="StudyMate AI",
    page_icon=str(Path(__file__).resolve().parent / "assets" / "logo.svg"),
    layout="wide",
    initial_sidebar_state="expanded"
)

ROOT = Path(__file__).resolve().parent
CSS = ROOT / "assets" / "style.css"
GRAPHIC = ROOT / "assets" / "graphics.svg"

if CSS.exists():
    st.html("<style>" + CSS.read_text() + """
    @keyframes card-reveal {
        from { transform: rotateY(90deg); opacity: .3; }
        to { transform: rotateY(180deg); opacity: 1; }
    }
    .flashcard-inner.is-flipped {
        animation: card-reveal .5s ease both;
    }
    </style>""")


# SESSION STATE

defaults = {
    "navigation": "Overview",
    "topic_input": "",
    "session": None,
    "history": [],
    "logs": [],
    "attempts": [],
    "module_index": 0,
    "card_index": 0,
    "revealed": False,
    "mastered": [],
    "question_index": 0,
    "answers": [],
    "quiz_round": 0,
    "quiz_finished": False,
    "revision": None,
    "review": None
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

S = st.session_state


# HELPERS

def html(content):
    st.html(content)


def clean(text):
    return re.sub(
        r"[\U0001F300-\U0001F6FF"
        r"\U0001F900-\U0001FAFF"
        r"\U0001F1E6-\U0001F1FF\uFE0F]",
        "",
        str(text)
    ).strip()


def safe(text):
    return escape(clean(text))


def navigate(page):
    S.navigation = page


def set_topic(topic):
    S.topic_input = topic


def header(label, title, description):
    html(f"""
    <div class="eyebrow">{safe(label)}</div>
    <div class="page-title">{safe(title)}</div>
    <div class="page-description">
        {safe(description)}
    </div>
    """)
    st.write("")


def empty(title, description):
    html(f"""
    <div class="empty-state">
        <div class="card-title">{safe(title)}</div>
        <div class="card-description">
            {safe(description)}
        </div>
    </div>
    """)
    st.button(
        "Start learning",
        on_click=navigate,
        args=("Overview",),
        use_container_width=True
    )


def reset_progress():
    S.module_index = 0
    S.card_index = 0
    S.revealed = False
    S.mastered = []
    S.question_index = 0
    S.answers = []
    S.quiz_finished = False
    S.quiz_round += 1


def run_agent(name, action, function, *args):
    start = time.perf_counter()

    try:
        result = function(*args)
        status = "Completed"
        return result

    except Exception:
        status = "Failed"
        raise

    finally:
        S.logs.append({
            "Agent": name,
            "Action": action,
            "Duration": round(
                time.perf_counter() - start, 2
            ),
            "Status": status,
            "Timestamp": datetime.now().strftime(
                "%H:%M:%S"
            )
        })


def generate(topic, level):
    start = time.perf_counter()

    with st.status(
        "Preparing your learning experience...",
        expanded=True
    ) as status:

        try:
            st.write("Teaching Agent: creating study modules")

            lesson = run_agent(
                "Teaching",
                "Generate lesson",
                teaching_agent,
                topic,
                level
            )

            st.write("Quiz Agent: creating assessments")

            quiz = run_agent(
                "Quiz",
                "Generate quiz and flashcards",
                quiz_agent,
                topic,
                lesson,
                level
            )

            session = {
                "id": time.time_ns(),
                "topic": topic,
                "level": level,
                "lesson": lesson,
                "quiz": quiz,
                "duration": round(
                    time.perf_counter() - start, 2
                ),
                "date": datetime.now().isoformat(
                    timespec="seconds"
                )
            }

            S.session = session
            S.history.append(session)
            S.review = None
            S.revision = None
            reset_progress()

            status.update(
                label="Learning experience ready",
                state="complete",
                expanded=False
            )

            return True

        except Exception as error:
            status.update(
                label="Generation unsuccessful",
                state="error"
            )
            st.error(
                "Unable to generate materials. "
                "The AI service may be temporarily unavailable."
            )
            st.caption(type(error).__name__)
            return False


def modules(lesson):
    parts = re.split(
        r"(?m)^###\s+",
        clean(lesson)
    )

    result = []

    for part in parts:
        if not part.strip():
            continue

        lines = part.strip().splitlines()

        if len(parts) == 1:
            result.append(("Study Guide", part))
        else:
            result.append((
                lines[0].strip(),
                "\n".join(lines[1:])
            ))

    return result or [("Study Guide", lesson)]


def download_session(session, key):
    st.download_button(
        "Download learning materials",
        json.dumps(
            session,
            indent=2,
            ensure_ascii=False
        ),
        file_name="studymate_session.json",
        mime="application/json",
        key=key
    )


# SIDEBAR

pages = [
    "Overview",
    "Learning Studio",
    "Agent Observatory",
    "Knowledge Arena",
    "Flashcard Studio",
    "Refinement Lab",
    "Research Analytics",
    "My Library"
]

with st.sidebar:
    logo = (ROOT / "assets" / "logo.svg").read_text()

    html(f"""
    <div class="brand-lockup">
        <img src="data:image/svg+xml;base64,{base64.b64encode(logo.encode()).decode()}" alt="StudyMate logo" width="36" height="36">
        <div>
            <div class="brand">studymate<span>.</span></div>
            <div class="brand-subtitle">The art of learning</div>
        </div>
    </div>
    """)

    st.write("")
    st.caption("WORKSPACE")

    page = st.radio(
        "Navigation",
        pages,
        key="navigation",
        label_visibility="collapsed"
    )

    st.divider()
    st.caption("YOUR ACTIVITY")

    st.metric("Study sessions", len(S.history))
    st.metric("Assessments", len(S.attempts))

    st.divider()
    st.caption("SYSTEM STATUS")
    st.write("Teaching Agent — Available")
    st.write("Quiz Agent — Available")

    st.write(
        "Evaluation Agent — Available"
        if evaluation_agent
        else "Evaluation Agent — Pending merge"
    )

    st.caption("StudyMate AI / Version 3.0")


# OVERVIEW

if page == "Overview":

    graphic = (
        GRAPHIC.read_text()
        if GRAPHIC.exists()
        else ""
    )

    html(f"""
    <div class="hero">
        <div class="hero-copy">
            <div class="eyebrow">
                Your intelligent study space
            </div>
            <div class="hero-title">
                Knowledge,<br>
                <em>beautifully simplified.</em>
            </div>
            <div class="hero-description">
                A more thoughtful way to learn.
                Explore complex ideas, build knowledge
                and master concepts through
                collaborative artificial intelligence.
            </div>
        </div>
        <div class="hero-graphic"><img src="data:image/svg+xml;base64,{base64.b64encode(graphic.encode()).decode()}" alt="StudyMate illustration"></div>
    </div>
    """)

    st.write("")
    st.caption("EXPLORE A TOPIC")

    cols = st.columns(4)

    suggestions = [
        "Machine Learning",
        "Neural Networks",
        "Gradient Descent",
        "Reinforcement Learning"
    ]

    for col, topic in zip(cols, suggestions):
        col.button(
            topic,
            on_click=set_topic,
            args=(topic,),
            use_container_width=True
        )

    with st.form("generate_form"):
        topic = st.text_input(
            "What would you like to learn?",
            placeholder="Enter any academic topic...",
            key="topic_input"
        )

        level = st.select_slider(
            "Learning level",
            options=[
                "Beginner",
                "Intermediate",
                "Advanced"
            ]
        )

        submitted = st.form_submit_button(
            "Launch learning session",
            use_container_width=True
        )

    if submitted:
        if not topic.strip():
            st.warning("Please enter a topic.")
        elif generate(topic.strip(), level):
            st.rerun()

    if S.session:
        st.subheader("Continue your learning")

        session = S.session

        st.write(
            f"**{clean(session['topic'])}** "
            f" / {session['level']}"
        )

        cols = st.columns(4)
        cols[0].metric(
            "Modules",
            len(modules(session["lesson"]))
        )
        cols[1].metric(
            "Questions",
            len(session["quiz"]["questions"])
        )
        cols[2].metric(
            "Flashcards",
            len(session["quiz"]["flashcards"])
        )
        cols[3].metric(
            "Generation time",
            f"{session['duration']}s"
        )

        st.button(
            "Open Learning Studio",
            type="primary",
            on_click=navigate,
            args=("Learning Studio",),
            use_container_width=True
        )

    st.write("")
    st.subheader("Designed around the way you learn")

    features = [
        (
            "01 / DISCOVER",
            "Learning Studio",
            "Explore ideas through focused reading modules."
        ),
        (
            "02 / MASTER",
            "Flashcard Studio",
            "Strengthen recall through active practice."
        ),
        (
            "03 / CHALLENGE",
            "Knowledge Arena",
            "Test your understanding one question at a time."
        )
    ]

    for col, feature in zip(st.columns(3), features):
        number, title, description = feature

        with col:
            html(f"""
            <div class="feature-card">
                <div class="card-number">{number}</div>
                <div class="card-title">{title}</div>
                <div class="card-description">
                    {description}
                </div>
            </div>
            """)

            st.button(
                "Explore",
                key=f"feature_{title}",
                on_click=navigate,
                args=(title,),
                use_container_width=True
            )


# LEARNING STUDIO

elif page == "Learning Studio":

    header(
        "01 / Discover",
        "Learning Studio",
        "Understand one concept at a time."
    )

    if not S.session:
        empty(
            "Your study space awaits",
            "Generate a learning session to begin."
        )

    else:
        session = S.session
        chapters = modules(session["lesson"])
        total = len(chapters)

        S.module_index = min(
            S.module_index,
            total - 1
        )

        index = S.module_index
        title, content = chapters[index]

        st.caption(
            f"{session['topic']} / {session['level']}"
        )

        st.progress((index + 1) / total)

        left, right = st.columns([1, 3])

        with left:
            st.caption("LEARNING MODULES")

            for i, (name, _) in enumerate(chapters):
                if st.button(
                    clean(name),
                    key=f"module_{i}",
                    type=(
                        "primary"
                        if i == index
                        else "secondary"
                    ),
                    use_container_width=True
                ):
                    S.module_index = i
                    st.rerun()

        with right:
            html(f"""
            <div class="reading-header">
                <div class="module-number">
                    Module {index + 1:02d} / {total:02d}
                </div>
                <div class="module-title">
                    {safe(title)}
                </div>
            </div>
            """)

            st.markdown(clean(content))

            st.divider()

            previous, following = st.columns(2)

            if previous.button(
                "Previous module",
                disabled=index == 0,
                use_container_width=True
            ):
                S.module_index -= 1
                st.rerun()

            if index < total - 1:
                if following.button(
                    "Next module",
                    type="primary",
                    use_container_width=True
                ):
                    S.module_index += 1
                    st.rerun()

            else:
                following.button(
                    "Test your knowledge",
                    type="primary",
                    on_click=navigate,
                    args=("Knowledge Arena",),
                    use_container_width=True
                )

        st.divider()

        st.download_button(
            "Download study guide",
            session["lesson"],
            "study_guide.md"
        )

        st.caption(
            "AI-generated material. Verify important "
            "facts against course references."
        )


# AGENT OBSERVATORY

elif page == "Agent Observatory":

    header(
        "System intelligence",
        "Agent Observatory",
        "Explore how specialized agents collaborate."
    )

    cols = st.columns(3)

    cols[0].metric("Designed agents", 3)
    cols[1].metric(
        "Available agents",
        3 if evaluation_agent else 2
    )
    cols[2].metric("Recorded executions", len(S.logs))

    agents = [
        (
            "01",
            "Teaching Agent",
            "Transforms academic topics into structured lessons."
        ),
        (
            "02",
            "Quiz Agent",
            "Creates assessments and active recall cards."
        ),
        (
            "03",
            "Evaluation Agent",
            "Reviews quality and provides improvement feedback."
        )
    ]

    for col, agent in zip(st.columns(3), agents):
        number, name, description = agent

        available = (
            name != "Evaluation Agent"
            or evaluation_agent is not None
        )

        with col:
            html(f"""
            <div class="agent-node
                {'agent-active' if available else ''}">
                <div class="eyebrow">Agent {number}</div>
                <div class="card-title">{name}</div>
                <div class="card-description">
                    {description}
                </div>
                <div class="card-description">
                    {'Available' if available else 'Pending merge'}
                </div>
            </div>
            """)

    st.write("")
    st.caption("SYSTEM ARCHITECTURE")

    st.graphviz_chart("""
    digraph {
        graph [
            bgcolor="transparent",
            rankdir=LR
        ]
        node [
            shape=box,
            style="rounded,filled",
            fillcolor="#1D2435",
            color="#A5B4FC",
            fontcolor="#F4F1EA",
            fontname="Arial"
        ]
        edge [color="#A5B4FC"]
        Topic -> Teaching
        Teaching -> Quiz
        Teaching -> Evaluation [style=dashed]
        Quiz -> Evaluation [style=dashed]
        Evaluation -> Teaching [style=dashed]
        Evaluation -> Quiz [style=dashed]
    }
    """)

    st.caption(
        "Dashed connections represent the optional "
        "evaluation and refinement workflow."
    )

    st.subheader("Execution history")

    if S.logs:
        df = pd.DataFrame(S.logs)
        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "Download execution logs",
            df.to_csv(index=False),
            "agent_logs.csv"
        )
    else:
        st.info("No agent executions recorded yet.")


# KNOWLEDGE ARENA

elif page == "Knowledge Arena":

    header(
        "03 / Challenge",
        "Knowledge Arena",
        "Build confidence through active assessment."
    )

    if not S.session:
        empty(
            "Your assessment awaits",
            "Create a learning session first."
        )

    else:
        questions = S.session["quiz"]["questions"]
        total = len(questions)

        if S.quiz_finished:

            score = sum(
                answer["correct"]
                for answer in S.answers
            )

            percent = round(100 * score / total)

            html(f"""
            <div class="completion-card">
                <div class="eyebrow">
                    Assessment complete
                </div>
                <div class="completion-score">
                    {percent}%
                </div>
                <div class="card-title">
                    {score} of {total} correct
                </div>
                <div class="card-description">
                    Every attempt is an opportunity
                    to strengthen your understanding.
                </div>
            </div>
            """)

            st.write("")

            for i, answer in enumerate(S.answers):
                question = questions[i]

                with st.expander(
                    f"Question {i + 1} — "
                    + (
                        "Correct"
                        if answer["correct"]
                        else "Incorrect"
                    )
                ):
                    st.write(clean(question["question"]))

                    st.write(
                        "Your answer:",
                        clean(question["options"][
                            answer["selected"]
                        ])
                    )

                    st.write(
                        "Correct answer:",
                        clean(question["options"][
                            question["correct_answer"]
                        ])
                    )

                    st.write(clean(question["explanation"]))

            a, b = st.columns(2)

            if a.button(
                "Try again",
                use_container_width=True
            ):
                S.question_index = 0
                S.answers = []
                S.quiz_finished = False
                S.quiz_round += 1
                st.rerun()

            b.button(
                "Review flashcards",
                type="primary",
                on_click=navigate,
                args=("Flashcard Studio",),
                use_container_width=True
            )

        else:
            i = S.question_index
            question = questions[i]

            answered = len(S.answers) > i

            st.progress(len(S.answers) / total)

            html(f"""
            <div class="quiz-question">
                <div class="question-counter">
                    QUESTION {i + 1:02d} / {total:02d}
                </div>
                <div class="question-text">
                    {safe(question['question'])}
                </div>
            </div>
            """)

            st.write("")

            selected = st.radio(
                "Choose your answer",
                options=list(range(
                    len(question["options"])
                )),
                format_func=lambda x: (
                    f"{chr(65+x)}. "
                    f"{clean(question['options'][x])}"
                ),
                index=(
                    S.answers[i]["selected"]
                    if answered else None
                ),
                key=f"answer_{S.quiz_round}_{i}",
                disabled=answered
            )

            if not answered:
                if st.button(
                    "Confirm answer",
                    type="primary",
                    disabled=selected is None,
                    use_container_width=True
                ):
                    S.answers.append({
                        "selected": selected,
                        "correct": (
                            selected ==
                            question["correct_answer"]
                        )
                    })
                    st.rerun()

            else:
                correct = S.answers[i]["correct"]

                answer_text = question["options"][
                    question["correct_answer"]
                ]

                html(f"""
                <div class="feedback-panel
                    {'feedback-correct' if correct
                    else 'feedback-incorrect'}">
                    <div class="card-title">
                        {'Correct answer' if correct
                        else 'Not quite'}
                    </div>
                    <div class="card-description">
                        Correct answer:
                        {safe(answer_text)}
                    </div>
                    <div class="card-description">
                        {safe(question['explanation'])}
                    </div>
                </div>
                """)

                st.write("")

                if st.button(
                    "Next question"
                    if i < total - 1
                    else "View results",
                    type="primary",
                    use_container_width=True
                ):
                    if i < total - 1:
                        S.question_index += 1

                    else:
                        S.quiz_finished = True

                        score = sum(
                            a["correct"]
                            for a in S.answers
                        )

                        S.attempts.append({
                            "Topic": S.session["topic"],
                            "Score": round(
                                100 * score / total, 1
                            ),
                            "Correct": score,
                            "Questions": total,
                            "Date": datetime.now().isoformat()
                        })

                    st.rerun()


# FLASHCARD STUDIO

elif page == "Flashcard Studio":

    header(
        "02 / Master",
        "Flashcard Studio",
        "Small moments of recall. Lasting understanding."
    )

    if not S.session:
        empty(
            "Your flashcard deck awaits",
            "Create a learning session first."
        )

    else:
        cards = S.session["quiz"]["flashcards"]
        total = len(cards)
        i = S.card_index
        card = cards[i]

        cols = st.columns(3)

        cols[0].metric(
            "Current card",
            f"{i + 1}/{total}"
        )

        cols[1].metric(
            "Mastered",
            len(S.mastered)
        )

        cols[2].metric(
            "Remaining",
            total - len(S.mastered)
        )

        st.progress(len(S.mastered) / total)

        html(f"""
        <div class="flashcard-stage">
            <div class="flashcard-stack">
                <div class="flashcard-inner
                    {'is-flipped' if S.revealed else ''}">

                    <div class="flashcard-face flashcard-front">
                        <div class="flashcard-label">
                            Recall / {i + 1:02d}
                        </div>
                        <div class="flashcard-text">
                            {safe(card['front'])}
                        </div>
                        <div class="flashcard-hint">
                            Think before revealing
                        </div>
                    </div>

                    <div class="flashcard-face flashcard-back">
                        <div class="flashcard-label">
                            Understanding
                        </div>
                        <div class="flashcard-text">
                            {safe(card['back'])}
                        </div>
                        <div class="flashcard-hint">
                            Reflect and rate your recall
                        </div>
                    </div>

                </div>
            </div>
        </div>
        """)

        if st.button(
            "Hide answer" if S.revealed
            else "Reveal answer",
            type="primary",
            use_container_width=True
        ):
            S.revealed = not S.revealed
            st.rerun()

        if S.revealed:
            a, b = st.columns(2)

            if a.button(
                "Still learning",
                use_container_width=True
            ):
                if i in S.mastered:
                    S.mastered.remove(i)

                S.card_index = (i + 1) % total
                S.revealed = False
                st.rerun()

            if b.button(
                "Mastered",
                use_container_width=True
            ):
                if i not in S.mastered:
                    S.mastered.append(i)

                S.card_index = (i + 1) % total
                S.revealed = False
                st.rerun()

        a, b = st.columns(2)

        if a.button(
            "Previous card",
            use_container_width=True
        ):
            S.card_index = (i - 1) % total
            S.revealed = False
            st.rerun()

        if b.button(
            "Next card",
            use_container_width=True
        ):
            S.card_index = (i + 1) % total
            S.revealed = False
            st.rerun()

        if len(S.mastered) == total:
            st.success(
                "All flashcards mastered. "
                "Your review is complete."
            )

        st.caption(
            "Mastery reflects your self-reported recall."
        )

        if st.button("Reset flashcard progress"):
            S.mastered = []
            S.card_index = 0
            S.revealed = False
            st.rerun()


# REFINEMENT LAB

elif page == "Refinement Lab":

    header(
        "Continuous improvement",
        "Refinement Lab",
        "Evaluate, reflect and improve learning materials."
    )

    if not S.session:
        empty(
            "No learning materials",
            "Generate a session before evaluating."
        )

    elif evaluation_agent is None:
        st.info(
            "The Evaluation Agent is not available "
            "on this branch yet. Once merged, "
            "this workflow will become available."
        )

    else:
        session = S.session

        if st.button(
            "Evaluate learning materials",
            type="primary"
        ):
            try:
                with st.spinner("Evaluating materials..."):
                    S.review = run_agent(
                        "Evaluation",
                        "Initial review",
                        evaluation_agent,
                        session["topic"],
                        session["lesson"],
                        session["quiz"],
                        session["level"]
                    )
                    S.revision = None

            except Exception as error:
                st.error(
                    "Evaluation failed: "
                    + type(error).__name__
                )

        if S.review:
            review = S.review

            fields = [
                "accuracy",
                "coverage",
                "clarity",
                "quiz_quality"
            ]

            for col, field in zip(
                st.columns(4), fields
            ):
                col.metric(
                    field.replace("_", " ").title(),
                    review[field]
                )

            st.metric(
                "Overall evaluation",
                review["overall_score"]
            )

            left, right = st.columns(2)

            with left:
                st.subheader("Strengths")
                for item in review["strengths"]:
                    st.write(clean(item))

            with right:
                st.subheader("Areas to improve")
                for item in review["weaknesses"]:
                    st.write(clean(item))

            with st.expander("Agent feedback"):
                st.write(
                    "**Teaching Agent**",
                    clean(review["teaching_feedback"])
                )

                st.write(
                    "**Quiz Agent**",
                    clean(review["quiz_feedback"])
                )

            if st.button(
                "Run refinement cycle",
                type="primary"
            ):
                try:
                    with st.status(
                        "Refining learning materials...",
                        expanded=True
                    ) as status:

                        st.write("Improving the study guide")

                        lesson = run_agent(
                            "Teaching",
                            "Refine lesson",
                            teaching_agent,
                            session["topic"],
                            session["level"],
                            review["teaching_feedback"]
                        )

                        st.write("Improving assessments")

                        quiz = run_agent(
                            "Quiz",
                            "Refine quiz",
                            quiz_agent,
                            session["topic"],
                            lesson,
                            session["level"],
                            review["quiz_feedback"]
                        )

                        st.write("Re-evaluating materials")

                        revised_review = run_agent(
                            "Evaluation",
                            "Refined review",
                            evaluation_agent,
                            session["topic"],
                            lesson,
                            quiz,
                            session["level"]
                        )

                        S.revision = {
                            "lesson": lesson,
                            "quiz": quiz,
                            "review": revised_review
                        }

                        status.update(
                            label="Refinement complete",
                            state="complete"
                        )

                except Exception as error:
                    st.error(
                        "Refinement failed: "
                        + type(error).__name__
                    )

            if S.revision:
                after = S.revision["review"]

                difference = round(
                    after["overall_score"]
                    - review["overall_score"], 1
                )

                st.metric(
                    "Refined overall score",
                    after["overall_score"],
                    delta=difference
                )

                comparison = pd.DataFrame([
                    {
                        "Metric": field.replace(
                            "_", " "
                        ).title(),
                        "Before": review[field],
                        "After": after[field]
                    }
                    for field in fields
                ])

                fig = px.bar(
                    comparison,
                    x="Metric",
                    y=["Before", "After"],
                    barmode="group",
                    template="plotly_dark",
                    color_discrete_sequence=[
                        "#818CF8",
                        "#B9DCCB"
                    ]
                )

                fig.update_yaxes(range=[0, 100])

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )

                before_tab, after_tab = st.tabs([
                    "Original guide",
                    "Refined guide"
                ])

                with before_tab:
                    st.markdown(clean(session["lesson"]))

                with after_tab:
                    st.markdown(clean(
                        S.revision["lesson"]
                    ))

                st.download_button(
                    "Download refined materials",
                    json.dumps(
                        S.revision,
                        indent=2,
                        ensure_ascii=False
                    ),
                    "refined_materials.json"
                )

        st.caption(
            "Evaluation scores are AI-generated estimates, "
            "not independently verified factual accuracy."
        )


# RESEARCH ANALYTICS

elif page == "Research Analytics":

    header(
        "Research and performance",
        "Research Analytics",
        "Explore measured system performance."
    )

    cols = st.columns(3)

    cols[0].metric(
        "Learning sessions",
        len(S.history)
    )

    cols[1].metric(
        "Agent executions",
        len(S.logs)
    )

    cols[2].metric(
        "Quiz attempts",
        len(S.attempts)
    )

    if S.history:
        st.subheader("Session generation time")

        df = pd.DataFrame([
            {
                "Session": i + 1,
                "Topic": item["topic"],
                "Seconds": item["duration"]
            }
            for i, item in enumerate(S.history)
        ])

        fig = px.bar(
            df,
            x="Session",
            y="Seconds",
            hover_data=["Topic"],
            template="plotly_dark",
            color_discrete_sequence=["#A5B4FC"]
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    if S.logs:
        st.subheader("Agent execution performance")

        df = pd.DataFrame(S.logs)

        completed = df[
            df["Status"] == "Completed"
        ]

        if not completed.empty:
            summary = completed.groupby(
                "Agent",
                as_index=False
            )["Duration"].mean()

            fig = px.bar(
                summary,
                x="Agent",
                y="Duration",
                template="plotly_dark",
                color_discrete_sequence=["#C4B5FD"]
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        st.download_button(
            "Download performance data",
            df.to_csv(index=False),
            "performance.csv"
        )

    if S.attempts:
        st.subheader("Assessment performance")

        df = pd.DataFrame(S.attempts)
        df["Attempt"] = range(1, len(df) + 1)

        fig = px.line(
            df,
            x="Attempt",
            y="Score",
            markers=True,
            hover_data=["Topic"],
            template="plotly_dark",
            color_discrete_sequence=["#B9DCCB"]
        )

        fig.update_yaxes(range=[0, 100])

        st.plotly_chart(
            fig,
            use_container_width=True
        )

        st.download_button(
            "Download assessment data",
            df.to_csv(index=False),
            "assessment_results.csv"
        )

    st.subheader("Single-agent baseline")

    baseline_path = (
        ROOT / "results" / "baseline_results.json"
    )

    if baseline_path.exists():
        try:
            baseline = json.loads(
                baseline_path.read_text()
            )

            with st.expander("View baseline results"):
                st.json(baseline)

            st.download_button(
                "Download baseline results",
                baseline_path.read_text(),
                "baseline_results.json"
            )

        except (ValueError, OSError):
            st.warning(
                "Baseline results could not be loaded."
            )

    else:
        st.info("Baseline results file not found.")

    st.caption(
        "Controlled single-agent versus multi-agent "
        "comparisons require matched topics, difficulty "
        "levels and consistent evaluation criteria."
    )


# MY LIBRARY

elif page == "My Library":

    header(
        "Your knowledge collection",
        "My Library",
        "Return to the ideas you have explored."
    )

    if not S.history:
        empty(
            "Your library is empty",
            "Your learning sessions will appear here."
        )

    else:
        search = st.text_input(
            "Search your library",
            placeholder="Search by topic..."
        )

        for session in reversed(S.history):

            if search.lower() not in (
                session["topic"].lower()
            ):
                continue

            with st.expander(
                f"{clean(session['topic'])} "
                f"/ {session['level']}"
            ):

                st.caption(session["date"])

                lesson_tab, quiz_tab, card_tab = st.tabs([
                    "Study guide",
                    "Assessment",
                    "Flashcards"
                ])

                with lesson_tab:
                    st.markdown(clean(session["lesson"]))

                with quiz_tab:
                    for q in session["quiz"]["questions"]:
                        st.write(
                            "**" + clean(q["question"]) + "**"
                        )
                        st.write(
                            clean(q["options"][
                                q["correct_answer"]
                            ])
                        )
                        st.write(clean(q["explanation"]))

                with card_tab:
                    for card in session["quiz"]["flashcards"]:
                        st.write(
                            "**" + clean(card["front"]) + "**"
                        )
                        st.write(clean(card["back"]))

                download_session(
                    session,
                    f"download_{session['id']}"
                )

        st.caption(
            "Library entries are stored for the current "
            "Streamlit session. Download materials "
            "to keep a permanent copy."
        )


# FOOTER

html("""
<div class="footer">
    STUDYMATE AI &nbsp; / &nbsp; LEARNING REIMAGINED
    <br><br>
    CMPSC 448 &nbsp; / &nbsp; MULTI-AGENT SYSTEMS
</div>
""")
