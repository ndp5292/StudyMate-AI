
<div align="center">

# StudyMate AI

### Think beyond. Learn without limits.

**A Collaborative Multi-Agent Intelligent Learning System**

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![Gemini](https://img.shields.io/badge/Google_Gemini-8E75B2?style=for-the-badge)
![Plotly](https://img.shields.io/badge/Plotly-3F4F75?style=for-the-badge&logo=plotly)

CMPSC 448 · Final Project · Fall 2026

The Pennsylvania State University

</div>

---

## Project Overview

StudyMate AI is a multi-agent intelligent learning
system designed to generate personalized educational
content, assess student understanding, and improve
learning materials through collaborative agent feedback.

Unlike a conventional single-agent AI chatbot,
StudyMate AI separates educational tasks into
specialized agents with distinct responsibilities.

The project investigates whether multi-agent
collaboration and iterative refinement can improve
the quality of AI-generated educational materials.

## Research Question

Can a collaborative multi-agent architecture improve
educational content accuracy, topic coverage, and
assessment quality compared to a single-agent system?

## System Architecture

The proposed architecture consists of three
specialized intelligent agents.

```mermaid
flowchart TD
    A[Student Input] --> B[Teaching Agent]
    B --> C[Quiz Agent]
    B --> D[Evaluation Agent]
    C --> D
    D -->|Feedback| B
    D -->|Feedback| C
    D --> E[Reviewed Learning Materials]
```

### Agent 01 — The Educator

**Teaching Agent**

- Generates personalized study guides.
- Adapts explanations to student difficulty levels.
- Provides practical examples and key concepts.
- Identifies common misconceptions.
- Accepts feedback for content refinement.

### Agent 02 — The Challenger

**Quiz Agent**

- Generates topic-specific practice questions.
- Produces answer choices and explanations.
- Assesses conceptual understanding.
- Generates flashcards for active recall.

### Agent 03 — The Reviewer

**Evaluation Agent**

- Evaluates educational content quality.
- Identifies factual errors and missing concepts.
- Reviews generated assessment questions.
- Provides actionable feedback.
- Supports iterative content refinement.

## Application Features

| Feature | Status |
|---|---|
| Personalized study guides | Implemented |
| Three learning difficulty levels | Implemented |
| Premium learning interface | Implemented |
| Agent execution tracking | Implemented |
| System architecture visualization | Implemented |
| Downloadable study materials | Implemented |
| Session performance analytics | Implemented |
| Searchable session library | Implemented |
| Quiz Agent (5 validated MCQs per lesson) | Implemented |
| AI-generated flashcards | Implemented |
| 20-topic evaluation dataset | Implemented |
| Single-agent baseline | Implemented |
| Agent feedback and refinement | Implemented (one cycle) |
| Comparative research dashboard | Implemented (shows saved results) |

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application development |
| Google Gemini API | Agent intelligence |
| Streamlit | Interactive web application |
| HTML and CSS | Custom interface design |
| Pandas | Data processing and analysis |
| Plotly | Interactive data visualization |
| Graphviz | System architecture visualization |
| GitHub | Version control and collaboration |
| GitHub Codespaces | Development environment |

## Repository Structure

```text
StudyMate-AI/
│
├── agents/
│   ├── __init__.py
│   ├── teaching_agent.py
│   ├── quiz_agent.py
│   └── evaluation_agent.py
│
├── assets/
│   └── style.css
│
├── data/
│   └── topics.json
│
├── evaluation/
│   ├── __init__.py
│   ├── baseline.py
│   ├── dataset.py
│   └── evaluate.py
│
├── tests/
│   └── test_member1.py
│
├── results/
├── report/
│
├── .streamlit/
│   └── config.toml
│
├── .env.example
├── .gitignore
├── app.py
├── config.py
├── main.py
├── requirements.txt
└── README.md
```

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/ndp5292/StudyMate-AI.git
cd StudyMate-AI
```

### 2. Create a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a local environment file:

```bash
cp .env.example .env
```

Add your own Gemini API key:

```env
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
```

API credentials must never be committed to GitHub.

### 5. Run the command-line application

```bash
python main.py
```

### 6. Launch the web application

```bash
streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

### 7. Try the Quiz Agent on its own

```bash
python -m agents.quiz_agent "Gradient Descent" Intermediate
```

### 8. Run the single-agent baseline

```bash
python -m evaluation.baseline --limit 3     # quick test
python -m evaluation.baseline               # all 20 topics
```

Results are saved to `results/baseline_results.json`.

### 9. Run the offline tests (no API key needed)

```bash
python -m unittest tests.test_member1 tests.test_pipeline -v
```

### 10. Run the multi-agent experiment

```bash
python -m evaluation.run_multi_agent --limit 2   # quick test
python -m evaluation.run_multi_agent             # all 20 topics
```

Results are saved to `results/multi_agent_results.json`.

## Research Methodology

The planned experimental evaluation compares two
system configurations using the same academic topics
and learning difficulty settings.

### Single-Agent Baseline

A single AI agent generates educational explanations
and assessment questions without specialized
inter-agent feedback.

Implemented in `evaluation/baseline.py`. The baseline
makes one API call that returns both the study guide and
the quiz. Its output uses the same format and passes the
same validation as the multi-agent pipeline, and it uses
the same model, temperature and answer shuffling, so the
two systems can be scored with identical metrics. It also
records execution time and API calls per run.

### Multi-Agent System

Three specialized agents collaborate to generate,
assess, review, and refine educational materials.

### Evaluation Dataset

`data/topics.json` contains 20 academic topics
(7 Beginner, 8 Intermediate, 5 Advanced). Each topic has
a reference answer, 5 to 7 key concepts with matching
keywords for automatic coverage checks, and 3 verifiable
key facts for accuracy checks. Areas covered:

- Artificial Intelligence
- Machine Learning
- Reinforcement Learning
- Computer Science
- Mathematics
- Data Science

### Evaluation Metrics

| Metric | Description |
|---|---|
| Factual Accuracy | Correctness of generated information |
| Topic Coverage | Inclusion of essential concepts |
| Quiz Correctness | Accuracy of questions and answers |
| Response Time | Total system execution time |
| Refinement Improvement | Quality change after agent feedback |

Both configurations will be evaluated using a
consistent rubric and reference materials.

Experimental results will be documented after
controlled testing is completed.

## Team Responsibilities

### Team Leader — Application and Integration

- Project architecture and repository management.
- Teaching Agent implementation.
- API configuration.
- Frontend development.
- Multi-agent system integration.
- Final demonstration coordination.

### Team Member 2 — Quiz and Dataset Development

- Quiz Agent implementation (`agents/quiz_agent.py`): five
  multiple-choice questions and five flashcards per lesson,
  level-specific prompts, feedback input for refinement,
  strict output validation, automatic retry with the
  validation error fed back to the model, and seeded
  shuffling so correct answers are not always option A.
- Flashcard generation (part of the Quiz Agent output).
- Evaluation dataset preparation (`data/topics.json`,
  `evaluation/dataset.py` with a keyword coverage metric).
- Single-agent baseline implementation
  (`evaluation/baseline.py`) with a dataset runner.
- Automatic wait-and-retry when the API is temporarily busy
  (503 high demand, 429 rate limit).
- Offline unit tests with a mocked API (`tests/test_member1.py`).

Integration notes: `quiz_agent()` raises `ValueError` for
bad inputs and `QuizGenerationError` if no valid quiz is
produced after 3 attempts. `agents.quiz_agent.LAST_RUN_INFO`
holds the API call count of the latest run for the
"Number of API calls" metric.

### Team Member 3 — Evaluation and Research

- Evaluation Agent implementation.
- Feedback and refinement mechanism.
- Experimental evaluation.
- Results visualization and analysis.

All team members contribute to testing,
documentation, and the final research report.

## Current Development Status

The Teaching, Quiz and Evaluation Agents are connected in
`pipeline.py` with one refinement cycle, and quizzes, flashcards
and scores are shown on the website. The multi-agent experiment
and independent grading are still pending.

## Limitations

- AI-generated content may contain factual errors.
- API availability depends on provider limits.
- Learning sessions are currently stored temporarily.
- Multi-agent collaboration may increase execution time.
- Educational quality requires independent validation.

## Academic Context

Developed as a final project for CMPSC 448
at The Pennsylvania State University, Fall 2026.

---

<div align="center">

### STUDYMATE AI

Intelligence meets curiosity.

Designed for curious minds.

</div>
