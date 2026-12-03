
import json
import streamlit as st
import pandas as pd
import plotly.express as px

from pathlib import Path
from datetime import datetime
from textwrap import dedent
from html import escape

from pipeline import run_pipeline


# ==========================================
# APPLICATION CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="StudyMate AI | Learning Studio",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ==========================================
# HTML RENDERING AND DESIGN SYSTEM
# ==========================================

def render_html(content):
    st.html(dedent(content).strip())


css_path = Path(__file__).parent / "assets" / "style.css"

if css_path.exists():
    st.html(f"<style>{css_path.read_text()}</style>")


# ==========================================
# SESSION STATE
# ==========================================

defaults = {
    "lesson": None,
    "result": None,
    "run_id": 0,
    "quiz_scores": {},
    "topic": "",
    "level": "Beginner",
    "duration": 0,
    "history": [],
    "agent_logs": [],
    "topic_input": "",
    "navigation": "Overview"
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# ==========================================
# REUSABLE UI COMPONENTS
# ==========================================

def section_label(text):

    render_html(
        f'<div class="section-label">'
        f'{escape(text)}</div>'
    )


def page_header(label, title, description):

    render_html(f"""
        <div class="eyebrow">
            {escape(label)}
        </div>
        <div class="page-heading">
            {escape(title)}
        </div>
        <div class="page-description">
            {escape(description)}
        </div>
    """)


def empty_state(icon, title, description):

    render_html(f"""
        <div class="empty-state">
            <div class="empty-icon">
                {escape(icon)}
            </div>
            <div class="empty-title">
                {escape(title)}
            </div>
            <div class="empty-description">
                {escape(description)}
            </div>
        </div>
    """)


def agent_card(
    number,
    symbol,
    name,
    role,
    description,
    color,
    active=False
):

    status_class = (
        "status-active"
        if active
        else "status-pending"
    )

    status = (
        "● OPERATIONAL"
        if active
        else "○ PENDING INTEGRATION"
    )

    render_html(f"""
        <div class="agent-card">
            <div class="agent-number">
                AGENT / {number}
            </div>

            <div class="agent-icon {color}">
                {symbol}
            </div>

            <div class="agent-name">
                {name}
            </div>

            <div class="agent-number">
                {role}
            </div>

            <div class="agent-description">
                {description}
            </div>

            <div class="{status_class}">
                {status}
            </div>
        </div>
    """)


def display_lesson():

    if not st.session_state.lesson:

        empty_state(
            "✧",
            "Your learning journey awaits",
            "Start a learning session from the "
            "Overview page to generate your "
            "personalized study guide."
        )

        return

    st.subheader(st.session_state.topic)

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Learning Level",
        st.session_state.level
    )

    c2.metric(
        "Execution Time",
        f"{st.session_state.duration:.2f}s"
    )

    result = st.session_state.result
    ran = {s["agent"] for s in result["steps"] if s["status"] == "Completed"}
    c3.metric("Agents Executed", f"{len(ran)} / 3")

    for problem in result["errors"]:
        st.warning(problem)

    st.divider()

    st.markdown(st.session_state.lesson)

    st.download_button(
        label="Download Study Guide",
        data=st.session_state.lesson,
        file_name="studymate_study_guide.md",
        mime="text/markdown",
        use_container_width=True
    )

    st.caption(
        "AI-generated educational content may "
        "contain errors. Verify important "
        "information using academic sources."
    )


def select_topic(topic):

    st.session_state.topic_input = topic


# ==========================================
# SIDEBAR NAVIGATION
# ==========================================

with st.sidebar:

    render_html("""
        <div class="brand-name">
            studymate<span class="brand-accent">.</span>
        </div>

        <div class="eyebrow">
            AI Learning Studio
        </div>
    """)

    st.divider()

    st.caption("WORKSPACE")

    page = st.radio(
        "Navigation",
        [
            "Overview",
            "Learning Studio",
            "Agent Observatory",
            "Knowledge Arena",
            "Flashcard Studio",
            "Refinement Lab",
            "Research Analytics",
            "My Library"
        ],
        key="navigation",
        label_visibility="collapsed"
    )

    st.divider()

    st.caption("SESSION ACTIVITY")

    st.metric(
        "Completed Sessions",
        len(st.session_state.history)
    )

    st.caption("SYSTEM STATUS")

    render_html("""
        <div class="status-active">
            ● THREE AGENTS CONNECTED
        </div>
    """)

    st.divider()

    st.caption("ACADEMIC RESEARCH PROJECT")

    st.write("CMPSC 448")

    st.caption("Penn State University")
    st.caption("Fall 2026 · Version 1.0")


# ==========================================
# TOP NAVIGATION LABEL
# ==========================================

render_html("""
    <div class="top-label">
        STUDYMATE AI / INTELLIGENT WORKSPACE
    </div>
""")


# ==========================================
# OVERVIEW
# ==========================================

if page == "Overview":

    render_html("""
        <div class="hero">

            <div class="orb"></div>

            <div class="eyebrow">
                The next era of learning
            </div>

            <div class="hero-title">
                Think beyond.<br>
                <span class="hero-accent">
                    Learn without limits.
                </span>
            </div>

            <div class="hero-description">
                A collaborative AI learning ecosystem
                designed to transform curiosity into
                understanding through personalized
                education, intelligent assessment
                and continuous refinement.
            </div>

        </div>
    """)

    section_label("01 / Begin your journey")

    st.subheader(
        "What would you like to master?"
    )

    st.caption("EXPLORE POPULAR TOPICS")

    topics = [
        "Machine Learning",
        "Neural Networks",
        "Reinforcement Learning",
        "Principal Component Analysis"
    ]

    topic_columns = st.columns(4)

    for column, suggested_topic in zip(
        topic_columns,
        topics
    ):

        with column:

            st.button(
                suggested_topic,
                key=f"topic_{suggested_topic}",
                on_click=select_topic,
                args=(suggested_topic,),
                use_container_width=True
            )

    with st.form("learning_session"):

        topic = st.text_input(
            "Your topic",
            placeholder=(
                "Explore any academic concept..."
            ),
            key="topic_input"
        )

        level = st.select_slider(
            "Personalize your learning level",
            options=[
                "Beginner",
                "Intermediate",
                "Advanced"
            ],
            value="Beginner"
        )

        generate = st.form_submit_button(
            "✦ Launch Learning Session",
            use_container_width=True
        )

    if generate:

        if not topic.strip():

            st.warning(
                "Please enter a topic to begin."
            )

        else:

            try:

                with st.status(
                    "Running the agents (this can take a minute)...",
                    expanded=True
                ) as status:

                    result = run_pipeline(topic, level, on_step=st.write)

                    lesson = result["final"]["lesson"]
                    duration = result["execution_time"]
                    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                    st.session_state.result = result
                    st.session_state.run_id += 1
                    st.session_state.lesson = lesson
                    st.session_state.topic = result["topic"]
                    st.session_state.level = level
                    st.session_state.duration = duration

                    st.session_state.history.append({
                        "Topic": result["topic"],
                        "Level": level,
                        "Duration": round(duration, 2),
                        "Date": timestamp,
                        "Lesson": lesson
                    })

                    for step in result["steps"]:
                        st.session_state.agent_logs.append({
                            "Agent": step["agent"],
                            "Action": step["action"],
                            "Duration": step["duration"],
                            "Status": step["status"],
                            "Timestamp": timestamp
                        })

                    status.update(
                        label="Learning session completed",
                        state="complete",
                        expanded=False
                    )

                st.rerun()

            except Exception as error:

                st.error(
                    "Unable to generate study materials. "
                    "Check your API configuration "
                    "or available quota."
                )

                st.caption(
                    f"Error type: {type(error).__name__}"
                )

    if st.session_state.lesson:

        section_label(
            "02 / Your learning experience"
        )

        display_lesson()

    section_label("03 / Meet the intelligence")

    st.subheader("Three minds. One mission.")

    st.caption(
        "Specialized agents working toward "
        "a shared learning objective."
    )

    a1, a2, a3 = st.columns(3)

    with a1:

        agent_card(
            "01",
            "✧",
            "The Educator",
            "TEACHING AGENT",
            "Transforms complex academic concepts "
            "into structured, personalized "
            "learning experiences.",
            "educator",
            True
        )

    with a2:

        agent_card(
            "02",
            "◈",
            "The Challenger",
            "QUIZ AGENT",
            "Challenges understanding through "
            "intelligent questions, practice "
            "and conceptual assessments.",
            "challenger",
            True
        )

    with a3:

        agent_card(
            "03",
            "◎",
            "The Reviewer",
            "EVALUATION AGENT",
            "Evaluates content quality and "
            "provides actionable feedback "
            "for continuous improvement.",
            "reviewer",
            True
        )


# ==========================================
# LEARNING STUDIO
# ==========================================

elif page == "Learning Studio":

    page_header(
        "Your personalized workspace",
        "Learning Studio",
        "Explore, understand and master new "
        "concepts at your own pace."
    )

    display_lesson()


# ==========================================
# AGENT OBSERVATORY
# ==========================================

elif page == "Agent Observatory":

    page_header(
        "System intelligence",
        "Agent Observatory",
        "Explore the multi-agent architecture "
        "and monitor actual agent execution."
    )

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Designed Agents",
        "3"
    )

    c2.metric(
        "Operational Agents",
        "3"
    )

    c3.metric(
        "Recorded Executions",
        len(st.session_state.agent_logs)
    )

    st.divider()

    section_label("01 / System architecture")

    st.graphviz_chart("""
        digraph {
            rankdir=TB;
            bgcolor="transparent";
            nodesep=0.6;
            ranksep=0.7;

            node [
                shape=box,
                style="rounded,filled",
                fontname="Arial",
                fontsize=12,
                fontcolor="#F8FAFC",
                color="#64748B",
                fillcolor="#151B29",
                margin=0.2
            ];

            edge [
                color="#A5B4FC",
                fontcolor="#94A3B8",
                fontname="Arial",
                fontsize=10
            ];

            Student [
                label="Student Input"
            ];

            Teacher [
                label="Teaching Agent",
                color="#A5B4FC"
            ];

            Quiz [
                label="Quiz Agent",
                color="#F0ABFC"
            ];

            Evaluator [
                label="Evaluation Agent",
                color="#6EE7B7"
            ];

            Output [
                label="Refined Learning Materials"
            ];

            Student -> Teacher;

            Teacher -> Quiz [
                label="Study Guide"
            ];

            Teacher -> Evaluator [
                label="Lesson"
            ];

            Quiz -> Evaluator [
                label="Assessment"
            ];

            Evaluator -> Teacher [
                label="Feedback",
                style=dashed
            ];

            Evaluator -> Quiz [
                label="Feedback",
                style=dashed
            ];

            Evaluator -> Output;
        }
    """)

    st.caption(
        "Teaching, Quiz and Evaluation Agents run in "
        "sequence, followed by one refinement cycle."
    )

    st.divider()

    section_label("02 / Execution activity")

    st.subheader("Agent Execution Logs")

    if st.session_state.agent_logs:

        logs = pd.DataFrame(
            st.session_state.agent_logs
        )

        st.dataframe(
            logs,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "Export Execution Logs",
            data=logs.to_csv(index=False),
            file_name="agent_execution_logs.csv",
            mime="text/csv"
        )

    else:

        empty_state(
            "◎",
            "No executions recorded",
            "Generate a learning session to "
            "observe actual agent activity."
        )


# ==========================================
# KNOWLEDGE ARENA
# ==========================================

elif page == "Knowledge Arena":

    page_header(
        "Challenge your understanding",
        "Knowledge Arena",
        "Intelligent assessments designed "
        "around your learning journey."
    )

    result = st.session_state.result
    quiz = result["final"]["quiz"] if result else None
    run_id = st.session_state.run_id
    scores = st.session_state.quiz_scores

    if not quiz:

        empty_state(
            "◈",
            "Your next challenge awaits",
            "Start a learning session from the Overview "
            "page to generate a quiz."
        )

    else:

        st.subheader(result["topic"])

        with st.form(f"quiz_{run_id}"):

            answers = [
                st.radio(
                    f"{n}. {item['question']}",
                    range(len(item["options"])),
                    format_func=lambda i, item=item: item["options"][i],
                    index=None,
                    key=f"q_{run_id}_{n}"
                )
                for n, item in enumerate(quiz["questions"], start=1)
            ]

            submitted = st.form_submit_button("Check answers")

        if submitted:

            if None in answers:

                st.warning("Answer every question first.")

            else:

                correct = 0

                for n, (item, answer) in enumerate(
                    zip(quiz["questions"], answers), start=1
                ):

                    right = item["options"][item["correct_answer"]]

                    if answer == item["correct_answer"]:
                        correct += 1
                        st.success(f"Question {n}: correct. {item['explanation']}")
                    else:
                        st.error(
                            f"Question {n}: the answer is \"{right}\". "
                            f"{item['explanation']}"
                        )

                scores[run_id] = (correct, len(answers))

    c1, c2, c3 = st.columns(3)

    answered = sum(total for _, total in scores.values())
    right_total = sum(right for right, _ in scores.values())

    c1.metric("Questions Answered", answered)
    c2.metric(
        "Mastery Score",
        f"{100 * right_total / answered:.0f}%" if answered else "—"
    )
    c3.metric("Quiz Sessions", len(scores))


# ==========================================
# FLASHCARD STUDIO
# ==========================================

elif page == "Flashcard Studio":

    page_header(
        "Active recall",
        "Flashcard Studio",
        "Turn complex concepts into memorable "
        "learning experiences."
    )

    result = st.session_state.result
    quiz = result["final"]["quiz"] if result else None

    if not quiz:

        empty_state(
            "▱",
            "Small cards. Big ideas.",
            "Start a learning session to generate flashcards."
        )

    else:

        st.caption("Think of your answer, then open the card.")

        for card in quiz["flashcards"]:

            with st.expander(card["front"]):

                st.markdown(card["back"])


# ==========================================
# REFINEMENT LAB
# ==========================================

elif page == "Refinement Lab":

    page_header(
        "Continuous improvement",
        "Refinement Lab",
        "Understand how collaborative agent "
        "feedback improves educational content."
    )

    result = st.session_state.result
    original = result["original"] if result else None
    refined = result["refined"] if result else None
    before = original["evaluation"] if original else None
    after = refined["evaluation"] if refined else None

    c1, c2, c3 = st.columns(3)

    c1.metric("Original Quality", before["overall_score"] if before else "—")
    c2.metric("Refined Quality", after["overall_score"] if after else "—")
    c3.metric(
        "Improvement",
        f"{after['overall_score'] - before['overall_score']:+.1f}"
        if before and after else "—"
    )

    st.caption(
        "Scores are the Evaluation Agent's own estimates, "
        "not an independent grade."
    )

    if before:

        table = {
            "Metric": ["Accuracy", "Coverage", "Clarity", "Quiz quality"],
            "Original": [
                before[k] for k in
                ("accuracy", "coverage", "clarity", "quiz_quality")
            ]
        }

        if after:
            table["Refined"] = [
                after[k] for k in
                ("accuracy", "coverage", "clarity", "quiz_quality")
            ]

        st.dataframe(pd.DataFrame(table), hide_index=True)

        section_label("Feedback sent back to the agents")
        st.markdown(f"**To Teaching Agent:** {before['teaching_feedback']}")
        st.markdown(f"**To Quiz Agent:** {before['quiz_feedback']}")

    st.divider()

    left, right = st.columns(2)

    for column, version, number, title in (
        (left, original, "01", "Original Content"),
        (right, refined, "02", "Refined Content")
    ):

        with column:

            section_label(f"Version {number}")
            st.subheader(title)

            if version:
                st.markdown(version["lesson"])
            else:
                empty_state(
                    "◎",
                    "Nothing here yet",
                    "Run a learning session from the Overview page."
                )


# ==========================================
# RESEARCH ANALYTICS
# ==========================================

elif page == "Research Analytics":

    page_header(
        "Evidence-driven intelligence",
        "Research Analytics",
        "Analyze execution performance and "
        "evaluate multi-agent collaboration."
    )

    if st.session_state.history:

        df = pd.DataFrame(
            st.session_state.history
        )

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "Completed Sessions",
            len(df)
        )

        c2.metric(
            "Average Response",
            f"{df['Duration'].mean():.2f}s"
        )

        c3.metric(
            "Fastest Response",
            f"{df['Duration'].min():.2f}s"
        )

        section_label(
            "01 / Execution performance"
        )

        df["Session"] = range(
            1,
            len(df) + 1
        )

        fig = px.bar(
            df,
            x="Session",
            y="Duration",
            color="Level",
            hover_data=["Topic"],
            template="plotly_dark",
            color_discrete_sequence=[
                "#A5B4FC",
                "#F0ABFC",
                "#6EE7B7"
            ]
        )

        fig.update_layout(
            paper_bgcolor="#090D16",
            plot_bgcolor="#151B29",
            font=dict(
                family="Inter",
                color="#F8FAFC"
            ),
            yaxis_title="Execution Time (seconds)",
            xaxis_title="Learning Session",
            legend_title="Difficulty",
            height=400,
            margin=dict(
                l=20,
                r=20,
                t=30,
                b=20
            )
        )

        fig.update_xaxes(dtick=1)

        st.plotly_chart(
            fig,
            use_container_width=True
        )

        st.dataframe(
            df[
                [
                    "Session",
                    "Topic",
                    "Level",
                    "Duration",
                    "Date"
                ]
            ],
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "Export Performance Data",
            data=df.drop(
                columns=["Lesson"]
            ).to_csv(index=False),
            file_name="session_performance.csv",
            mime="text/csv"
        )

    else:

        empty_state(
            "◈",
            "Intelligence in numbers",
            "Generate learning sessions to "
            "collect real execution performance data."
        )

    st.divider()

    section_label("02 / Comparative evaluation")

    st.subheader(
        "Single-Agent vs. Multi-Agent"
    )

    rows = []

    for label, filename in (
        ("Single agent", "baseline_results.json"),
        ("Multi-agent (refined)", "multi_agent_results.json")
    ):

        path = Path(__file__).parent / "results" / filename

        if not path.exists():
            continue

        runs = [
            r for r in json.loads(path.read_text(encoding="utf-8"))["runs"]
            if r["status"] == "ok"
        ]

        if not runs:
            continue

        # Baseline records are flat; multi-agent records nest "refined".
        content = [r.get("refined") or r for r in runs]

        rows.append({
            "System": label,
            "Topics": len(runs),
            "Lesson coverage %": round(sum(
                c["lesson_keyword_coverage"]["coverage"] for c in content
            ) / len(runs), 1),
            "Quiz coverage %": round(sum(
                c["quiz_keyword_coverage"]["coverage"] for c in content
            ) / len(runs), 1),
            "Seconds per topic": round(
                sum(r["execution_time"] for r in runs) / len(runs), 1),
            "API calls per topic": round(
                sum(r["api_calls"] for r in runs) / len(runs), 2)
        })

    if rows:

        st.dataframe(
            pd.DataFrame(rows),
            use_container_width=True,
            hide_index=True
        )

        st.caption(
            "Coverage is keyword matching against data/topics.json. "
            "It does not measure factual accuracy. Compare systems "
            "only when both cover the same topics."
        )

    else:

        empty_state(
            "⇄",
            "Research experiments pending",
            "Run the experiment scripts to see results here."
        )


# ==========================================
# MY LIBRARY
# ==========================================

elif page == "My Library":

    page_header(
        "Your knowledge collection",
        "My Library",
        "Revisit, organize and download "
        "your learning sessions."
    )

    st.metric(
        "Saved Learning Sessions",
        len(st.session_state.history)
    )

    if st.session_state.history:

        search = st.text_input(
            "Search your library",
            placeholder="Find a learning session..."
        )

        matching_sessions = [
            (i, session)
            for i, session in enumerate(
                st.session_state.history
            )
            if search.lower()
            in session["Topic"].lower()
        ]

        if not matching_sessions:

            st.info(
                "No matching learning sessions."
            )

        for i, session in reversed(
            matching_sessions
        ):

            with st.expander(
                f"{session['Topic']} "
                f"| {session['Level']}"
            ):

                st.caption(session["Date"])

                st.caption(
                    f"Execution time: "
                    f"{session['Duration']:.2f}s"
                )

                st.markdown(
                    session["Lesson"]
                )

                st.download_button(
                    "Download Study Guide",
                    data=session["Lesson"],
                    file_name=(
                        f"study_guide_{i + 1}.md"
                    ),
                    mime="text/markdown",
                    key=f"download_{i}"
                )

    else:

        empty_state(
            "▱",
            "A library built by curiosity",
            "Your generated learning sessions "
            "will automatically appear here."
        )

    st.caption(
        "Learning sessions are stored temporarily "
        "during the current browser session."
    )


# ==========================================
# FOOTER
# ==========================================

render_html("""
    <div class="custom-footer">
        STUDYMATE AI · INTELLIGENCE MEETS CURIOSITY
        <br><br>
        DESIGNED FOR CURIOUS MINDS
        <br>
        CMPSC 448 · PENN STATE UNIVERSITY · FALL 2026
    </div>
""")
