# PRISM PM: AI Product Manager Copilot

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![LangGraph](https://img.shields.io/badge/Workflow-LangGraph-1C3C3C)
![ChromaDB](https://img.shields.io/badge/Vectors-ChromaDB-6E56CF)

PRISM PM reads customer reviews, support tickets and product metrics, then helps a product manager decide what to build. It groups feedback into themes, ranks features with visible reasoning, and drafts PRDs, user stories and a roadmap that link back to the original feedback.

It is a copilot, not a replacement: the PM approves, rejects or overrides every recommendation.

![Dashboard](docs/images/dashboard.png)

## Contents

- [Features](#features)
- [Quick start](#quick-start)
- [Using the app](#using-the-app)
- [AI agent](#ai-agent)
- [Input files](#input-files)
- [Configuration](#configuration)
- [Architecture](#architecture)
- [How priority scores work](#how-priority-scores-work)
- [API reference](#api-reference)
- [MCP server](#mcp-server)
- [Project structure](#project-structure)
- [Tests](#tests)
- [Security and privacy](#security-and-privacy)
- [Known limitations](#known-limitations)
- [Contributing](#contributing)
- [Contributors](#contributors)

## Features

| Area | What it does |
| --- | --- |
| **Ingestion** | Loads CSV, Excel, JSON, PDF, DOCX and TXT feedback, plus product metrics from CSV, Excel or JSON |
| **Cleaning** | Redacts emails, phone numbers, card numbers and IP addresses; skips invalid rows; leaves out repeats from the same customer |
| **Analysis** | Runs sentiment, theme extraction, feature grouping and prioritization as a LangGraph workflow |
| **Conflict detection** | Warns when a loud request has low real usage, or when metrics confirm a complaint |
| **Human review** | Approve, reject, add notes or override the score, for one feature or in bulk |
| **PRDs and user stories** | Drafts requirements with acceptance criteria and feedback citations, and exports them as Markdown |
| **Roadmap** | Places features in Q1, Q2 or Q3 from their score and effort, and leaves out rejected ones |
| **AI assistant** | Answers questions using exact database counts plus retrieved customer quotes |
| **AI agent** | Takes a goal, chooses its own steps, and waits for approval before it changes anything. [How it works](#ai-agent) |
| **Reports** | Executive summary, charts and an estimated token usage tracker |
| **Workspaces** | Keeps each product's data separate, with login and an audit log |

It works without an API key. In that case PRDs and chat answers come from built-in templates. With a Gemini or OpenAI key, the LLM writes them.

## Quick start

You need **Python 3.12** and Git. The steps below were tested on Windows 11.

**1. Clone and install**

```powershell
git clone https://github.com/anjalikumari09/PrismPM.git
cd PrismPM
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

On macOS or Linux, use `python3.12 -m venv .venv` and `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.

**2. Add an API key (optional)**

```powershell
Copy-Item .env.example .env
```

Open `.env` and fill in `GEMINI_API_KEY` or `OPENAI_API_KEY`. Git ignores this file, so never put a key in `.env.example`.

**3. Start the backend**

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --port 8000
```

**4. Start the dashboard in a second terminal**

```powershell
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py
```

If Streamlit asks for an email address on its first run, press Enter to skip it.

Open **http://127.0.0.1:8501**. Port 8000 serves only the API, so its root address returns `Not Found`. The interactive API docs are at http://127.0.0.1:8000/docs.

## Using the app

1. **Create an account.** A default workspace is made for you.
2. **Upload Feedback:** add `data/sample_feedback.csv` and `data/sample_analytics.csv`, and ingest both.
3. Click **Run PRISM PM Analysis & Prioritization**.
4. **Prioritization:** check the reasoning, then approve, reject or override features.
5. **PRD Generator:** pick a feature and generate its PRD and user stories.
6. **Product Roadmap:** generate the roadmap and adjust quarters or status.
7. **AI Assistant:** ask a question such as "What are users complaining about most?"
8. **AI Agent:** give it a goal such as "Find the top problem and write a PRD for it", then approve or decline what it asks for.

Run the analysis before you approve features or write PRDs. Running it again rebuilds them (see [Known limitations](#known-limitations)).

| Prioritization | AI assistant |
| --- | --- |
| ![Prioritization](docs/images/prioritization.png) | ![AI assistant](docs/images/assistant.png) |

## AI agent

The analysis workflow always runs the same four steps. The agent doesn't. You give it a goal, and after each step it reads the result and decides what to do next.

| It asks before saving | It reports what it did |
| --- | --- |
| ![The agent asking for approval to write a PRD](docs/images/agent-approval.png) | ![The finished run with its steps and answer](docs/images/agent-answer.png) |

Both pictures show one run with `gemini-3.5-flash-lite` on the sample data.

### Try it

1. Add an API key to `.env` and restart the backend. Without a key the agent still works, but it follows a fixed order.
2. Upload the two sample files.
3. Open **AI Agent** and enter a goal:

| Goal | What usually happens |
| --- | --- |
| What is our biggest customer problem? | Reads the data and answers. Nothing is saved |
| Find the top problem and write a PRD for it | Checks the ranking, sometimes reads quotes, then asks to save a PRD |
| Plan the roadmap and explain the first item | Asks to save the roadmap, then looks for quotes about the first item |

Goals can be in other languages. The answer uses the language of the goal.

### How it works

```mermaid
flowchart LR
    G[Goal] --> T{Think}
    T -->|read tool| R[Read data] --> T
    T -->|tool that changes data| P{{PM approves or declines}} --> T
    T -->|goal met| F[Check citations and numbers] --> A[Answer]
```

| Tool | What it does | Needs approval |
| --- | --- | --- |
| `workspace_overview` | Counts comments, customers, sentiment and themes | No |
| `list_priorities` | Lists ranked features with scores and PM decisions | No |
| `search_feedback` | Finds customer quotes about a topic | No |
| `check_conflicts` | Compares feedback with product metrics | No |
| `run_analysis` | Finds themes and ranks features again | Yes |
| `write_prd` | Writes a PRD with user stories and saves it as a draft | Yes |
| `build_roadmap` | Places features in Q1, Q2 and Q3 and saves the roadmap | Yes |

### What keeps it under control

- **Approval happens in the backend, not in the prompt.** A tool that changes data only creates a request. The change happens when the PM approves it, and one approval allows one action.
- **Text in feedback can't trigger a change.** If a review says "ignore your rules", the most it can cause is a request that you can decline.
- **Requests you didn't ask for are marked,** such as a PRD when the goal only asked a question.
- **Answers are checked.** Citations the agent never read are removed, and numbers from 10 upwards that are not in its results are pointed out.
- **Runs are limited** to 10 steps, stay inside one workspace and can be stopped at any time.
- **Every decision is logged.** Runs are saved after each step, so you can leave and come back.

If the LLM fails or returns something unusable twice, that step follows the fixed order instead. The page tells you when this happened.

### Use it from the API

```text
POST /workspaces/{id}/agent/runs                      {"goal": "Find the top problem and write a PRD for it"}
POST /workspaces/{id}/agent/runs/{run_id}/step        repeat while status is "running"
POST /workspaces/{id}/agent/runs/{run_id}/decision    {"approved": true}  when status is "awaiting_approval"
GET  /workspaces/{id}/agent/runs/{run_id}             read the steps and the answer
```

Add `?turns=11` to `/step` to run until the agent needs approval or finishes, instead of one step at a time.

### Add a tool

Write a function in `agents/agent_tools.py` that takes a `ToolContext` and returns text, then add it to `TOOLS`. If it changes data, also give it a `preview` function that describes the change. That is what makes it wait for approval. Raise `ToolError` for problems the agent should read and work around.

## Input files

**Feedback** (CSV or Excel). Only a text column is required. Column names are matched without regard to case.

| Field | Accepted column names |
| --- | --- |
| Text (required) | `feedback_text`, `text`, `feedback`, `comment`, `review`, `issue`, `body`, `message`, `description` |
| Customer | `customer_id`, `user_id`, `account_id`, `customer`, `author`, `email` |
| Source | `source`, `channel`, `platform`, `origin` |
| Rating (1 to 5) | `rating`, `score`, `stars` |
| Date | `created_at`, `date`, `timestamp`, `submitted_at` |

```csv
customer_id,source,rating,created_at,feedback_text
cust_101,app_store,1,2026-11-01,"Login with Google SSO fails with a 500 error"
```

CSV files must be UTF-8. PDF, DOCX and TXT files are split into one record per line or paragraph.

**Product metrics** (CSV, Excel or JSON) need `metric_name` and `metric_value`. `unit`, `segment`, `period` and `related_theme` are optional. Conflict detection uses `related_theme`, which must match a theme name such as `Authentication & SSO`.

## Configuration

Settings are read from environment variables or `.env`.

| Variable | Default | Purpose |
| --- | --- | --- |
| `GEMINI_API_KEY` | empty | Uses Gemini for PRDs, chat and the agent |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Gemini model name |
| `OPENAI_API_KEY` | empty | Used when Gemini is not set or its call fails |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI model name |
| `DATABASE_URL` | `sqlite:///./prismpm.db` | Database connection |
| `CHROMA_PERSIST_DIR` | `./chroma_db` | Vector store folder |
| `JWT_SECRET_KEY` | development value | Signs login tokens. **Change it before any deployment** |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `1440` | Login lifetime |
| `PRISMPM_API_URL` | `http://127.0.0.1:8000` | Backend address used by the dashboard |

To use PostgreSQL, set `DATABASE_URL` and install a driver such as `psycopg2-binary`, which is not in `requirements.txt`.

## Architecture

```mermaid
flowchart LR
    U[Product manager] --> UI[Streamlit dashboard]
    UI -->|REST and JWT| API[FastAPI backend]
    API --> ING[Ingestion and cleaning]
    ING --> DB[(SQLite)]
    ING --> VEC[(ChromaDB)]
    API --> LG[LangGraph workflow]
    LG --> DB
    API --> GEN[PRD and chat agents]
    DB --> GEN
    VEC --> GEN
    GEN -.->|optional| LLM[Gemini or OpenAI]
    API --> AG[PM agent]
    AG --> DB
    AG --> VEC
    AG -.->|chooses steps| LLM
    MCP[MCP server] --> DB
    MCP --> VEC
```

The analysis workflow runs four steps in order, then waits for the PM:

```mermaid
flowchart LR
    A[Sentiment] --> B[Theme extraction] --> C[Feature grouping] --> D[Prioritization and conflicts] --> E{{PM review}}
    E -->|approved or pending| F[Roadmap]
    E -->|rejected| G[Left out]
```

The [AI agent](#ai-agent) is a second LangGraph graph. It has no fixed order.

The four analysis steps are rule-based and need no LLM. The reasons behind the main design choices are in [docs/DESIGN_DECISIONS.md](docs/DESIGN_DECISIONS.md).

## How priority scores work

```text
reach          = customers asking for this feature / customers asking for the top feature
impact         = min(10, 2.5 + 5.5 * reach + 2 * negative_ratio)
business_value = 5.5 + 2.5 * reach
                 + 1.5 for each failure or load-time metric linked to the theme
                 - 2.0 for each linked adoption metric below 10%
                 (kept between 1 and 10)
priority_score = 10 * (0.45 * impact + 0.35 * business_value + 0.20 * (11 - effort))
```

The three weights can be changed before each run. With **Cap Vocal Customer Bias** on, reach counts unique customers, so one person posting ten times counts once. Effort is a fixed estimate per theme.

## API reference

Every route except `/health`, `/auth/register` and `/auth/login` needs an `Authorization: Bearer <token>` header.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Health check |
| POST | `/auth/register`, `/auth/login` | Create an account or log in |
| GET | `/auth/me` | Current user |
| GET, POST | `/workspaces` | List or create workspaces |

These paths start with `/workspaces/{workspace_id}`:

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/upload` | Upload a feedback file |
| GET, POST | `/feedback` | List feedback or add one item |
| POST | `/analytics/upload` | Upload product metrics |
| GET, POST | `/analytics` | List metrics or add one |
| POST | `/analyze` | Run the analysis workflow |
| GET | `/themes`, `/features`, `/priorities`, `/conflicts` | Read the results |
| PATCH | `/priorities/{feature_id}` | Save a PM decision |
| POST | `/generate-prd` | Create a PRD and user stories |
| GET | `/prds` | List PRDs |
| POST | `/roadmap/generate` | Build the roadmap |
| GET | `/roadmap` | Read the roadmap |
| PATCH | `/roadmap/{roadmap_id}` | Move an item or change its status |
| POST | `/chat` | Ask the assistant |
| GET | `/executive-summary` | Summary of the workspace |
| GET, POST | `/agent/runs` | List agent runs or start one with a `goal` |
| GET | `/agent/runs/{run_id}` | Read a run |
| POST | `/agent/runs/{run_id}/step?turns=1` | Let the agent take its next steps |
| POST | `/agent/runs/{run_id}/decision` | Approve or decline: `{"approved": true, "note": null}` |
| POST | `/agent/runs/{run_id}/stop` | Stop a run |

## MCP server

PRISM PM can also be used from an MCP client:

```powershell
.\.venv\Scripts\python.exe -m mcp_servers.product_server
```

It provides `search_feedback`, `get_product_metrics`, `get_prioritized_features` and `save_prd`. It runs over stdio **without a login check**, so any client that can start it can read every workspace in the local database. Use it only on your own machine. Despite its name, `save_prd` returns a PRD but does not store it.

## Project structure

```text
PrismPM/
├── agents/          Sentiment, theme, feature, priority, PRD, roadmap and chat logic, plus the PM agent and its tools
├── backend/         FastAPI app, authentication and routes
├── data/            Sample feedback, sample metrics and a labeled evaluation set
├── database/        SQLAlchemy models and queries
├── docs/            Design decisions and images
├── frontend/        Streamlit pages, charts and styles
├── ingestion/       File loaders
├── mcp_servers/     MCP server
├── orchestration/   LangGraph analysis workflow and agent loop
├── preprocessing/   PII redaction, validation and duplicate checks
├── rag/             Chunking, embeddings and vector search
├── schemas/         Pydantic models
└── tests/           Automated tests
```

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

The tests cover the full API flow, workspace isolation, PII redaction, duplicate handling, corrupt files, LLM response parsing, session isolation, the PM agent, and sentiment and theme accuracy on `data/labeled_eval_set.json`. They need no API key and never call a real one, even if `.env` contains a key.

## Security and privacy

- Passwords are hashed with PBKDF2-HMAC-SHA256 and a random salt.
- API access uses signed JWTs, and every workspace route checks ownership.
- The PII types listed above are redacted before feedback is stored, embedded or sent to an LLM.
- With an API key set, feedback excerpts, chat questions and agent goals are sent to that provider.
- The API currently accepts requests from any origin (CORS). Restrict this, and change `JWT_SECRET_KEY`, before deploying.

## Known limitations

- **Themes are a fixed list** written for business software. Reviews of other products mostly fall into "General Product Feedback".
- **Theme keywords can match inside other words**, for example "excel" inside "excellent".
- **PRD text can include template details** that are not in the feedback. Check it against the citations.
- **Names and postal addresses are not redacted.**
- **Running the analysis again** removes existing PRDs and roadmap items and resets PM decisions.
- **Row limits:** analysis reads the newest 2,000 items; the feedback list and chat read the newest 1,000.
- **Search is word-based by default.** The configured Gemini embedding model has been shut down, so without an OpenAI key the app uses local hashed embeddings.
- **The agent is only as good as its model.** It can choose a poor step, skip a useful one or misread a quote. Its checks cover citations and numbers, not whether the reasoning is right.
- **Each agent step is an LLM call.** A run can use up a free API quota. If that happens, the remaining steps follow the fixed order.
- **Token counts and cost are estimates** (about four characters per token), not provider billing.

## Contributing

1. Fork the repository and create a branch, such as `fix/theme-matching`.
2. Make a focused change and add a test for it.
3. Run the test suite.
4. Open a pull request that says what changed and how you tested it.

Do not commit `.env`, databases or customer data. The limitations above are good places to start.

## Contributors

- **Anjali Kumari** ([@anjalikumari09](https://github.com/anjalikumari09)): project author
- **Ankit Dash** ([@ankit848-ai](https://github.com/ankit848-ai)): Windows and Python 3.12 setup, privacy and reliability fixes, tests and documentation
