
import streamlit as st
import time
import pandas as pd
import plotly.express as px

from pathlib import Path
from datetime import datetime
from textwrap import dedent
from html import escape

from agents.teaching_agent import teaching_agent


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

    c3.metric(
        "Agents Executed",
        "1 / 3"
    )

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
            ● TEACHING AGENT AVAILABLE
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

            start_time = time.perf_counter()

            try:

                with st.status(
                    "Initializing learning session...",
                    expanded=True
                ) as status:

                    st.write(
                        "Connecting to Teaching Agent..."
                    )

                    st.write(
                        "Generating personalized content..."
                    )

                    lesson = teaching_agent(
                        topic.strip(),
                        level
                    )

                    if not lesson:

                        raise ValueError(
                            "Empty model response."
                        )

                    duration = (
                        time.perf_counter()
                        - start_time
                    )

                    st.session_state.lesson = lesson

                    st.session_state.topic = (
                        topic.strip()
                    )

                    st.session_state.level = level

                    st.session_state.duration = (
                        duration
                    )

                    timestamp = datetime.now().strftime(
                        "%Y-%m-%d %H:%M:%S"
                    )

                    st.session_state.history.append({
                        "Topic": topic.strip(),
                        "Level": level,
                        "Duration": round(duration, 2),
                        "Date": timestamp,
                        "Lesson": lesson
                    })

                    st.session_state.agent_logs.append({
                        "Agent": "Teaching Agent",
                        "Action": "Generated study guide",
                        "Duration": round(duration, 2),
                        "Status": "Completed",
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
            "challenger"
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
            "reviewer"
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
        "1"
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
        "Planned multi-agent architecture. "
        "Quiz and Evaluation Agents are "
        "awaiting integration."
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

    empty_state(
        "◈",
        "Your next challenge awaits",
        "Interactive quizzes, instant explanations "
        "and knowledge scores will become available "
        "after the Quiz Agent is integrated."
    )

    c1, c2, c3 = st.columns(3)

    c1.metric("Questions Answered", "0")
    c2.metric("Mastery Score", "—")
    c3.metric("Quiz Sessions", "0")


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

    empty_state(
        "▱",
        "Small cards. Big ideas.",
        "Personalized flashcards and active recall "
        "exercises will become available after "
        "Quiz Agent integration."
    )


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

    c1, c2, c3 = st.columns(3)

    c1.metric("Original Quality", "—")
    c2.metric("Refined Quality", "—")
    c3.metric("Improvement", "—")

    st.caption(
        "Quality metrics will be populated "
        "using actual evaluation results."
    )

    st.divider()

    left, right = st.columns(2)

    with left:

        section_label("Version 01")

        st.subheader("Original Content")

        if st.session_state.lesson:

            st.markdown(
                st.session_state.lesson
            )

        else:

            empty_state(
                "✧",
                "No original content",
                "Generate a study guide first."
            )

    with right:

        section_label("Version 02")

        st.subheader("Refined Content")

        empty_state(
            "◎",
            "Awaiting refinement",
            "The Evaluation Agent will review "
            "the original material and provide "
            "feedback for improvement."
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

    empty_state(
        "⇄",
        "Research experiments pending",
        "Comparative accuracy, coverage, quiz "
        "quality and execution-time results "
        "will appear after controlled experiments."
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
