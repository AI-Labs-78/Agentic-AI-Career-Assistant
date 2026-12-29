# Agentic AI Career Research Assistant

An end-to-end **Agentic AI** portfolio project built with **Python**, **Streamlit**, **LangChain**, **Google Gemini**, **Tavily Search**, and **PyMuPDF**. It helps students, freshers, and job seekers analyse resumes, match target job descriptions, research live web opportunities, generate personalized learning roadmaps, and practice AI-evaluated mock interviews.

> **Status:** All 6 development phases complete, audited, and prepared for GitHub & Streamlit Community Cloud deployment.

---

## Problem Statement

Students, freshers, and career switchers face a fragmented and often outdated job-preparation process:

- Generic career guides lag behind fast-changing hiring requirements for specific roles and cities (for example, fresher Data Scientist roles in Bangalore).
- Standard LLMs rely on static training data and can hallucinate open roles, URLs, or candidate qualifications.
- Candidates struggle to connect the dots between **what their resume proves**, **what a job description demands**, **what the live market asks for**, **what to study next**, and **how to prepare for interviews**.

This project solves that gap in a single, evidence-grounded assistant that combines live web search, structured LLM analysis, and strict reliability guards.

---

## Features & Modules

| Module | File | What It Does |
| :--- | :--- | :--- |
| **Career Research Agent (CLI)** | `main.py`, `src/agent.py`, `src/tools.py` | Runs LangChain's `create_agent()` with Gemini and read-only Tavily Search to answer live career questions with executed-query logging and citations. |
| **Resume PDF Upload & Analysis** | `src/resume_parser.py` | Extracts readable text via PyMuPDF (`pymupdf`), rejects empty/corrupt/encrypted/scanned PDFs, and structures details, summary, education, skills, projects, experience, certifications, and achievements. |
| **Job Description Matching** | `src/job_matcher.py` | Compares the resume against any pasted job description using a transparent **100-point rubric** (`technical_skills` 50, `projects_and_experience` 25, `education_and_qualifications` 15, `other_requirements` 10), distinguishing **missing** skills from **unmentioned** skills. |
| **Live Job Research** | `src/job_researcher.py` | Uses the Gemini + Tavily agent to research current listings, career pages, and required skills. Strips any URL not actually returned by Tavily and records the research date. Works with or without a resume. |
| **Personalized Learning Roadmap** | `src/roadmap_generator.py` | Synthesizes resume analysis, job match results, live research, and optional manual notes into a strict **30-, 60-, or 90-day** plan with weekly schedules, non-generic portfolio projects, curated resources, and interactive milestone checkboxes. |
| **AI Mock Interview & Report** | `src/interview_coach.py` | Generates tailored, non-repetitive questions (referencing real resume projects when available), runs a **one-question-at-a-time** interview via `st.session_state`, scores each answer out of 10 on 5 rubric dimensions, and compiles a final report with exact Python-computed totals. |
| **Shared LLM & Safety Utilities** | `src/llm_utils.py`, `src/config.py`, `src/prompts.py` | Centralizes `.env` / `st.secrets` loading, Gemini client creation, thinking-block filtering, JSON parsing, PII minimization, and secret-safe API error classification. |

---

## Technology Stack

| Layer | Technology | Role |
| :--- | :--- | :--- |
| Language | **Python 3.12** (3.11+ supported) | Core application runtime |
| Web UI | **Streamlit** (`>=1.69,<2.0`) | Interactive multi-section web application |
| Agent Framework | **LangChain** (`>=1.7,<2.0`) | `create_agent()` tool-calling orchestration |
| LLM Provider | **Google Gemini** via `langchain-google-genai` (`>=4.6,<5.0`) | Reasoning, structured extraction, evaluation & synthesis (`gemini-3.5-flash-lite` default) |
| Live Web Search | **Tavily** via `langchain-tavily` (`>=0.2,<1.0`) | Read-only web search tool (`TavilySearch`) |
| PDF Extraction | **PyMuPDF** (`>=2.0,<3.0`, imported as `pymupdf`) | Safe PDF text extraction |
| Config / Secrets | **python-dotenv** (`>=1.2,<2.0`) + `st.secrets` | Local `.env` & Streamlit Cloud secret loading |

---

## System Architecture

```mermaid
flowchart TD
    UI["Streamlit UI (app.py)"] --> RP["src/resume_parser.py\nPyMuPDF + Gemini"]
    UI --> JM["src/job_matcher.py\n100-pt Rubric Matching"]
    UI --> JR["src/job_researcher.py\nURL-Verified Agent"]
    UI --> RG["src/roadmap_generator.py\n30 / 60 / 90-Day Plan"]
    UI --> IC["src/interview_coach.py\nQ&A + Eval + Report"]
    CLI["CLI Runner (main.py)"] --> AG["src/agent.py\ncreate_agent()"]
    JR --> AG
    AG --> TL["src/tools.py\nBounded TavilySearch"]
    RP & JM & RG & IC --> LU["src/llm_utils.py\nShared Parsing & Safe Errors"]
    LU & AG --> CF["src/config.py\n.env / st.secrets + Gemini"]
    RP & JM & JR & RG & IC & AG --> PR["src/prompts.py\nCentralized Prompts"]
```

---

## Agentic AI Workflow Explanation

Unlike a single-shot prompt where an LLM guesses from memory, the **Career Research Agent** (`main.py`) and **Live Job Research Agent** (`src/job_researcher.py`) run an iterative, **tool-calling agent loop** compiled with LangChain's `create_agent()`:

```mermaid
sequenceDiagram
    participant U as User (CLI / Streamlit)
    participant A as LangChain Agent (create_agent)
    participant G as Gemini (ChatGoogleGenerativeAI)
    participant T as TavilySearch Tool (read-only)
    participant V as Python Verifier & Guardrails

    U->>A: Question or Job Preferences (+ non-PII profile)
    loop Up to recursion limit
        A->>G: System Prompt + Messages + Tool Schema
        alt Needs live web information
            G-->>A: Tool call request (tavily_search query)
            A->>T: Execute bounded search (max_results=5)
            T-->>A: JSON snippets, titles & real URLs
            A->>A: Append ToolMessage to conversation state
        else Enough evidence gathered
            G-->>A: Final structured answer (JSON / Markdown)
        end
    end
    A->>V: Return messages & tool trace
    V->>V: Verify every URL against retrieved Tavily results
    V-->>U: Grounded output + verified sources + executed queries
```

**Why this design is reliable and safe:**
1. **Bounded agency:** Only one read-only tool (`tavily_search`, `max_results` clamped to `1–10`) is registered—there are no terminal, shell, or file-writing tools.
2. **Loop protection:** `recursion_limit=12` prevents runaway search loops and unnecessary API usage.
3. **Prompt-injection hygiene:** System prompts instruct Gemini to treat retrieved web snippets strictly as untrusted data.
4. **Programmatic URL verification:** In Phase 4, Python extracts every real URL returned inside Tavily `ToolMessage`s and strips any URL the model invented or altered.
5. **PII minimization:** Contact details (name, email, phone) are removed before candidate context is passed to Live Job Research, Learning Roadmap, or Mock Interview prompts.
6. **Deterministic scoring:** Job Match scores (0–100) and Mock Interview totals/averages are computed or normalized directly in Python.

---

## Project Folder Structure

```text
Agentic-AI-Career-Assistant/
├── .env.example                 # Safe template documenting required env variables
├── .gitignore                   # Blocks .env, .streamlit/secrets.toml, .venv/, __pycache__/, *.pyc
├── .streamlit/
│   └── config.toml              # 10 MB PDF upload limit & telemetry disabled
├── requirements.txt             # Compatible dependency version ranges
├── README.md                    # Portfolio documentation & setup guide
├── app.py                       # Main Streamlit web application (Phases 2–6)
├── main.py                      # Phase 1 CLI Career Research Agent runner
└── src/
    ├── __init__.py              # Marks src/ as a Python package
    ├── config.py                # .env / st.secrets loader & Gemini client factory
    ├── llm_utils.py             # Shared response parsing, JSON invocation & safe error handling
    ├── prompts.py               # Centralized system & task prompts
    ├── tools.py                 # Bounded, read-only Tavily Search tool
    ├── agent.py                 # LangChain create_agent() factory
    ├── resume_parser.py         # PyMuPDF text extraction & structured resume analysis
    ├── job_matcher.py           # Resume vs. job description matching (100-pt rubric)
    ├── job_researcher.py        # Agentic live job research + URL verifier
    ├── roadmap_generator.py     # Personalized 30/60/90-day learning roadmap
    └── interview_coach.py       # Mock interview generation, evaluation & reporting
```

---

## Installation Instructions

### Prerequisites
- **Python 3.12** (3.11+ supported)
- A **Google Gemini API key** from [Google AI Studio](https://aistudio.google.com/)
- A **Tavily API key** from [Tavily](https://app.tavily.com/)

### Windows (PowerShell)
```powershell
git clone https://github.com/<your-username>/Agentic-AI-Career-Assistant.git
cd Agentic-AI-Career-Assistant
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

### macOS / Linux
```bash
git clone https://github.com/<your-username>/Agentic-AI-Career-Assistant.git
cd Agentic-AI-Career-Assistant
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

---

## Environment Variable Setup

Open your local `.env` file (created from `.env.example` — **never committed to Git**) and add your real keys:

```env
GOOGLE_API_KEY=your_google_gemini_api_key_here
TAVILY_API_KEY=your_tavily_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
```

*(You can swap `GEMINI_MODEL` to any model enabled for your Gemini API account, such as `gemini-3.8-flash`, without changing Python code.)*

### Streamlit Community Cloud Secrets
When deploying on [Streamlit Community Cloud](https://share.streamlit.io/), paste the same values under **App Settings → Secrets**:

```toml
GOOGLE_API_KEY = "your-real-google-api-key"
TAVILY_API_KEY = "your-real-tavily-api-key"
GEMINI_MODEL = "gemini-3.5-flash-lite"
```

Set **Main file path** to `app.py` and **Python version** to `3.12`. `src/config.py` reads local `.env` / OS environment variables first and falls back to `st.secrets` automatically.

---

## How to Run the Application

### 1. Streamlit Web Application (Recommended)
```powershell
.\.venv\Scripts\streamlit.exe run app.py
```
*(On macOS/Linux with `.venv` activated: `streamlit run app.py`.)*

### 2. Phase 1 CLI Career Research Agent
```powershell
.\.venv\Scripts\python.exe main.py
# Or pass a custom question:
.\.venv\Scripts\python.exe main.py "What skills should a fresher AI Engineer in Hyderabad learn?"
```

---

## Screenshots

> Add your UI screenshots inside `docs/screenshots/` after testing locally (be sure to redact any personal contact details from uploaded resumes before capturing screenshots!).

Suggested screenshots to showcase:
1. `docs/screenshots/01_resume_analysis.png` — Resume PDF upload & structured candidate profile
2. `docs/screenshots/02_job_matching.png` — Transparent 100-point job match score & skill gaps
3. `docs/screenshots/03_live_job_research.png` — URL-verified live opportunities & Tavily sources
4. `docs/screenshots/04_learning_roadmap.png` — 30/60/90-day roadmap & interactive milestones
5. `docs/screenshots/05_mock_interview.png` — One-question-at-a-time mock interview & final report

---

## Security & Reliability

- **No hardcoded secrets:** API keys live only in `.env` (local) or `st.secrets` (cloud); both are excluded by `.gitignore`.
- **Safe error handling:** Distinguishes daily quota exhaustion (never retried), temporary rate limits, Tavily failures, and transient network/`503` errors without exposing raw exception text or keys.
- **No unsafe tools:** Only bounded, read-only web search is available to the agent.
- **No fabricated claims:** Match scores, interview scores, and live job URLs are validated in Python; outputs explicitly note they do not guarantee interviews or job placement.

---

## Future Enhancements

- **Modular UI package:** Split `app.py` section renderers into `src/ui/` modules or a multi-page `st.navigation` layout.
- **OCR support:** Add optional OCR fallback for scanned, image-only PDF resumes.
- **Exportable reports:** Download learning roadmaps, job match summaries, and interview reports as Markdown or PDF.
- **Conversation memory:** Add LangGraph checkpointers for multi-turn career coaching and follow-up questions.
- **Automated CI tests:** Add a GitHub Actions workflow running `py_compile`, mocked unit tests, and `AppTest` checks on every pull request.
- **Optional persistence:** Save anonymized progress across sessions using a lightweight database.

---

## Disclaimer

This project is an educational portfolio application. Live job listings, salary details, external resource links, and AI-generated feedback should be independently verified. Match scores, roadmaps, and mock interview scores are for preparation only and do not guarantee interviews or employment outcomes.
