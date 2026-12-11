# CodePilot — Claude-inspired coding assistant

A course-based coding assistant extended with a browser demo, source citations, session isolation, a lightweight retrieval baseline, and regression tests. The original Educosys capstone modules and author metadata are retained. The web demo and reliability changes were added for Anshul Dikshit's portfolio.

**This is an independent learning project, not an Anthropic product.** The configured inference provider is Groq; an Anthropic model is not required.

## Two runtimes

| | Browser demo | Local course CLI |
| --- | --- | --- |
| Purpose | Explore and review a sample or uploaded codebase | Experiment with the original agent workflows |
| Retrieval | BM25 lexical baseline with Python AST chunks or overlapping line chunks | Chroma semantic retrieval; optional Qdrant semantic/hybrid modules |
| Model | Groq OpenAI-compatible chat API | Groq, OpenAI, or Anthropic |
| Operations | Explain, review, plan changes, propose patches | Code search, conversation checkpoints, task planning and local file tools |
| Execution | No shell, MCP, or code execution | Shell/MCP disabled by default; explicit trusted-local opt-in |
| Storage | SQLite chat history; bounded in-memory uploads | SQLite checkpoints/task store; local vector storage |

The public browser app does not claim to be an autonomous executor. Proposed patches and plans are text for human review. The desktop integrations require their own environment and smoke tests; a successful web demo does not validate all desktop providers.

## Run the browser demo on Windows

From this `capstone_project` directory:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-web.txt
Copy-Item .env.example .env  # only if .env does not already exist
.\.venv\Scripts\python.exe -m uvicorn educosys_claude.web.app:app --host 127.0.0.1 --port 8765
```

Open http://127.0.0.1:8765. Without a key the app returns explicitly labelled source-search excerpts, not simulated AI answers. To enable generation, put `GROQ_API_KEY` in `.env`, keep `LLM_MODEL` set to an available Groq model (default `openai/gpt-oss-20b`), then restart the server.

Try:

- How does inventory reservation prevent overselling?
- How are cart discounts calculated and validated?
- Review the session expiration logic for edge cases.
- Plan adding an inventory restock operation with validation.

Click a source reference to inspect the actual indexed code and line numbers. Use **Open a project ZIP** to load your own public/sample code. ZIP upload accepts at most 2 MB compressed, 1 MB source, and 150 files; config/credential files, dependency folders, symlinks, and traversal paths are excluded or rejected. The uploaded code is never imported or executed. Do not upload private code or secrets.

## Tests and reproducible evaluation

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe scripts/evaluate_retrieval.py
```

Tests cover task graph validation, cross-project task IDs, failed-dependency propagation, Windows MCP interpolation, workspace boundaries, archive validation, retrieval, session isolation, cross-origin rejection, quotas, and API success/failure paths. AI unit tests use a mock transport and spend no model tokens.

The evaluation is **file-level Hit@1 on 12 developer-authored questions over 3 sample files**. Its result is not a general retrieval benchmark, hallucination score, or answer-accuracy measurement. Do not advertise it as a broad accuracy percentage.

## Deploy without upgrading to a paid plan

This Python application needs a Python web service. The provided Render configuration explicitly selects `plan: free`; Vercel is not needed for this same-origin frontend/backend deployment.

1. Push this directory as the root of a dedicated GitHub repository, retaining course attribution. Do not push `.env`, `.venv`, `data`, `.educosys`, or credentials.
2. In Render, connect the repository and use the included Blueprint, or create a **Free** Python web service.
3. Build command: `pip install -r requirements-web.txt`.
4. Start command: `uvicorn educosys_claude.web.app:app --host 0.0.0.0 --port $PORT`.
5. Health check: `/health`. Set `GROQ_API_KEY`, `LLM_MODEL`, and a random `APP_SESSION_SECRET` in Render's secret environment settings.
6. Optionally set `DEMO_ACCESS_CODE` to limit who can generate answers. Source search remains available without the code.
7. Visit the deployed HTTPS URL and verify a real answer, clickable source reference, a ZIP upload, and an independent browser session before adding a Live link to a resume.

Render free instances can sleep and lose local data on restart; this deployment intentionally treats uploads and chat history as disposable demo data. Session cookies last one hour. Uploaded project indexes expire after one hour of inactivity and may be evicted when 20 uploaded sessions are active. Provider calls default to 40 per day globally and 8 per browser session **within the running process**; process restarts reset these in-memory counters. They are demo abuse controls, not a financial spending guarantee. Keep the model account on its free tier and do not enable paid upgrades.

For a local Docker check:

```powershell
docker build -t codepilot .
docker run --rm -p 7860:7860 --env-file .env codepilot
```

The Docker build excludes `.env`; keys are supplied only at runtime. Deployment API credentials (`RENDER_API_KEY` and `GITHUB_TOKEN`) are for the local deployment helper only and must never be configured in the running web app.

## Local course CLI

```powershell
.\.venv\Scripts\python.exe -m pip install -e .
$env:WORKSPACE_ROOT = (Resolve-Path .\demo_repository).Path
.\.venv\Scripts\educosys_claude.exe
```

Launch from the repository you want to index, or use an absolute workspace path with the updated CLI. Local embeddings use FastEmbed and download the configured model on first use. Python 3.13+ uses Python AST parsing and line-chunk fallbacks because the legacy bundled Tree-sitter grammar wheels are not supported there; Python 3.12 retains the original Tree-sitter path. Non-Python files use line chunks when Tree-sitter is unavailable.

The default index is Chroma. Live watching is enabled only for Chroma; the Qdrant modules are optional and should be configured and verified separately. Automatic memory summarization is connected to the agent. Semantic caching is disabled by default because conversation-sensitive cache reuse requires further evaluation.

`ALLOW_SHELL=true` enables arbitrary shell execution only for a trusted local session. Path checks are not an OS sandbox. Do not expose the CLI agent, MCP tools, or shell commands to public web requests. `ENABLE_MCP=true` additionally requires Node.js/npx and the appropriate GitHub token.

## Resume claims

Use `RESUME.md` for a factual course-based project entry. Claim only features demonstrated in your own working setup. Add the actual repository and Live URL after deployment succeeds; do not invent latency, accuracy, users, or throughput figures.
