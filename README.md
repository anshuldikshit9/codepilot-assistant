# CodePilot — Claude-inspired coding assistant

A course-based coding assistant extended with a browser demo, source citations, session isolation, a lightweight retrieval baseline, approval-gated repository edits, and regression tests. The original Educosys capstone modules and author metadata are retained. The web demo and reliability changes were added for Anshul Dikshit's portfolio.

**This is an independent learning project, not an Anthropic product.** The configured inference provider is Groq; an Anthropic model is not required.

## Two runtimes

| | Browser demo | Local course CLI |
| --- | --- | --- |
| Purpose | Explore and review a sample or uploaded codebase | Experiment with the original agent workflows |
| Retrieval | BM25 lexical baseline with Python AST chunks or overlapping line chunks | Chroma semantic retrieval; optional Qdrant semantic/hybrid modules |
| Model | Groq OpenAI-compatible chat API | Groq, OpenAI, or Anthropic |
| Operations | Explain, review, plan, generate file changes, review diffs, accept/reject, export source | Code search, conversation checkpoints, task planning and local file tools |
| Execution | No shell, MCP, or code execution | Shell/MCP disabled by default; explicit trusted-local opt-in |
| Storage | SQLite chat history; bounded in-memory uploads | SQLite checkpoints/task store; local vector storage |

The browser app stages structured file changes for human review, with browser-mediated local saving on the hosted site. Accepting a file updates the isolated session, or the selected repository in explicitly enabled local mode. It never executes repository code or model-generated commands. The desktop integrations require their own environment and smoke tests; a successful web demo does not validate all desktop providers.

## Use the hosted web app with real files

Open [CodePilot on Render](https://codepilot-anshul.onrender.com).

1. Click **Open folder** or **Open files**. On supported desktop Chromium browsers, these connect browser filesystem handles. Other browsers use an upload picker; **Upload individual files** is always available.
2. Review the file checklist and load only the files you want the assistant to see. The selected contents are uploaded to the server; AI requests send relevant source to Groq. Handles and absolute local paths are never sent.
3. Choose **Make changes**, describe a focused edit, and review the colored diff for every proposed file.
4. **Accept file** approves it in the session. **Save to laptop** separately asks for browser write permission, compares the local file with the original snapshot, then writes the approved result. **Reject file** makes no changes.
5. With ordinary uploads, use **Download file** or **Download current source**. Deletions have a separate downloadable patch and must be applied manually unless folder access is connected. **Original backup** downloads the pre-edit version while the proposal is active.

A folder connection can create nested files and delete approved files. Individually connected file handles can modify existing files; new files and deletions require folder access or a download/manual operation. Conflicts, denied permissions, and write failures remain visible and do not get reported as successful saves. Saving is per file, not a multi-file transaction. Concurrent modifications are checked before writing and after opening the write stream; this is not a cross-process filesystem lock.

The page renders Markdown tables, headings, lists, quotes, code blocks and safe HTTP(S) links. Raw HTML is escaped. This is a small Markdown subset, not a complete CommonMark implementation.

**Session limits:** select up to 150 supported UTF-8 source/Markdown/plain-text files, 120 KB each and 1 MB total. Hidden files, dependency folders, binary files and configuration formats are excluded. PDF, Word, Excel and images are not editable in this MVP. Browser handles are held only in memory: reload disconnects local saving; download accepted edits before reopening a selection. The server's session copies/proposals also expire or disappear on restart. Downloaded files must be placed back at their displayed relative paths.

## Repository editing workflow (local mode)

From `capstone_project`, with the existing virtual environment and dependencies installed:

```powershell
.\.venv\Scripts\python.exe scripts/start_local.py
```

Open [CodePilot](http://127.0.0.1:8765), choose **Open repository**, and enter an absolute folder path such as `C:\Projects\my-app`. This may be a Git repository or an ordinary source folder. Select **Make changes**, describe the task, then inspect each file's colored diff. **Accept file** writes that file; **Reject file** discards its proposed edit. Nothing is written before acceptance. If a file changed on disk after it was loaded, acceptance fails without overwriting it; reopen the repository and generate a fresh proposal.

The launcher enables `CODEPILOT_LOCAL_EDIT=1` and binds only to `127.0.0.1`. Local file access also requires a loopback client and localhost hostname, and is disabled on Render. Do not expose local editing through a reverse proxy or tunnel. Path restrictions are application checks, not an OS sandbox against concurrent malicious filesystem manipulation.

In the hosted app, upload a ZIP instead. Accept/reject works on an isolated session copy; **Download current source** exports the supported source files, including accepted changes. This is a source-only export, not a complete repository backup: dependencies, hidden files, configuration and unsupported files are omitted. The sample workspace is also an isolated copy.

### Boundaries and honest limitations

- At most 150 source files / 1 MB total; local files and generated replacements are limited to 120 KB each. Select a smaller source folder for larger projects.
- Supported editing: plain text (.txt), Python, JavaScript/TypeScript, JSX/TSX, HTML/CSS, Markdown, Java, Go, Rust, C/C++, C#, Ruby, PHP, Swift, Kotlin. UTF-8 text only. Hidden/configuration files are excluded; do not put credentials in source code.
- Generation receives the file tree and up to 60,000 characters of complete source files, prioritized by retrieval. Existing files outside that context cannot be edited. A proposal can touch at most eight files.
- Files are reviewed independently. Accepting only some related edits can leave a feature incomplete. Changes are not a multi-file transaction. No test execution, shell, Git commit/push, dependency installation, automatic retry loop, or undo UI is provided.
- Python replacements are syntax-checked, not functionally verified. The model can still produce incorrect code. Run your own tests after accepting edits.
- Proposals and source workspaces live in process memory; reload preserves them while the session is active, but a server restart, one-hour idle expiry, or eviction loses them. Download accepted sandbox edits before leaving. Local accepted edits remain on disk.
- Only one pending proposal is allowed per session. Review every file before generating another. Opening a repository/ZIP or resetting replaces the current session workspace and pending proposal.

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
node --test tests/browser.test.cjs
.\.venv\Scripts\python.exe scripts/evaluate_retrieval.py
```

Tests cover task graph validation, cross-project task IDs, failed-dependency propagation, Windows MCP interpolation, workspace boundaries, archive validation, retrieval, session isolation, cross-origin rejection, quotas, and API success/failure paths. Repository-editing tests cover creation, modification, deletion, rejection, replay, stale-file conflicts, Windows line endings, path validation, context restrictions, local access gates, cross-session decisions, and ZIP export. AI unit tests use a mock transport and spend no model tokens. Dependency-free Node tests cover Markdown output safety and browser filesystem behavior using simulated handles; they complement, rather than replace, real native-picker checks.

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
