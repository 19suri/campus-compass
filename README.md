# Campus Compass

**Version 1.1.0** - [Release notes](RELEASE_NOTES.md) · [Download this version](https://github.com/19suri/campus-compass/archive/refs/tags/v1.1.0.zip)

A personal career workspace for B.Tech students and freshers: keep a master resume, discover student-friendly jobs, prepare resumes from your existing facts, and track applications. Run it on your own computer with your own local AI model or API account.

**React + TypeScript frontend · Python + FastAPI backend · SQLite storage · MIT license**

[Local performance measurements and reproducible benchmark](PERFORMANCE.md)

This is a source installation with local web servers, not a one-click desktop installer. Connect your personal Codex/Claude Code agent or successfully test a model before the main workspace opens. No model weights, developer API key or private resume data are included.

[Install](#install) · [Set up local ai](#set-up-local-ai) · [First use](#first-use) · [How it works](#how-it-works) · [Troubleshooting](#troubleshooting)

## What you can do

- Maintain skills, projects, experience, education and certifications in one master resume.
- Discover jobs from Y Combinator, Remote OK, Internshala, Deloitte, EY, KPMG, PwC, Remotive and Arbeitnow, subject to source availability.
- Import actual listing details from LinkedIn, Indeed, Wellfound, Naukri or another public HTTPS job page in Discover. These imports use the same eligibility, matching and resume preparation flow; importing sends no application.
- Filter opportunities for third-year students, final-semester students and graduated freshers.
- Find downloaded GGUF chat-model candidates and start a selected local llama.cpp runtime.
- Connect an existing Ollama/LM Studio server, or use your own OpenAI/Claude API account.
- Prepare job-specific selections of existing resume facts, with an inclusion audit.
- Export text, LaTeX source and Overleaf-compatible ZIPs.
- Track drafts, simulations, confirmed applications and user-reported employer outcomes separately.
- Customize page colours, reading size, spacing, accent colour and your profile.
- Optionally prepare matching jobs in the background or use your own submission connector.

The structured master editor currently requires entering your facts; automatic resume-PDF import is not built into the UI. Review every prepared resume before using it.

## Requirements

| Component | What you need |
| --- | --- |
| Python | Python 3.12 is the CI-tested baseline; use a virtual environment. [Download Python](https://www.python.org/downloads/). |
| Node.js/npm | Node.js 22.12+; CI uses Node 22. npm comes with Node.js. [Download Node.js](https://nodejs.org/en/download). |
| Git | Needed for cloning/updating; ZIP download is an alternative. |
| Browser | A modern browser on the same computer as the backend. |
| Local AI | A compatible downloaded chat model and runtime, or an already running local model server. GPU is optional. |
| Internet | Needed for initial dependencies/model downloads, live job discovery and optional cloud inference. |

Local model memory requirements exceed the download size and depend on context length and runtime. CPU works but can be slow. Windows has been exercised locally; macOS/Linux commands are included, but their model-runtime setup has not been verified on every platform. Docker is optional and unnecessary for the default SQLite setup.

## Install

### 1. Download the project

```sh
git clone https://github.com/19suri/campus-compass.git
cd campus-compass
```

Alternatively, use **Code → Download ZIP** on [GitHub](https://github.com/19suri/campus-compass), extract it and open a terminal in the extracted folder containing `package.json` and `requirements.txt`. Run all commands below from that folder.

### 2. Windows: install dependencies and start the backend

In PowerShell:

```powershell
python --version
node --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

If Windows exposes Python as `py`, use `py -3.12 -m venv .venv` instead. The environment-file copy is optional for default settings and does not replace an existing `.env`. Do not put personal credentials in `.env.example`.

### 3. Windows: start the frontend in a second terminal

Open another PowerShell terminal in the same project folder:

```powershell
npm ci
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

If PowerShell blocks the `npm.ps1` shim, use `npm.cmd` for these npm commands. No virtual-environment activation or execution-policy change is required.

Open **http://127.0.0.1:5173**. Keep both terminals running. API documentation is at http://127.0.0.1:8000/docs; health is at http://127.0.0.1:8000/api/health.

### macOS and Linux

Backend terminal:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
if [ ! -f .env ]; then cp .env.example .env; fi
.venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Second terminal, in the project folder:

```sh
npm ci
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

The browser URL is the same. Install a model runtime built for your operating system and processor; a Windows `.exe` cannot run directly on macOS/Linux.

## Set up local AI

Choose one of the following paths. Local inference needs no cloud API key, and the app does not automatically switch to a cloud provider if a local model fails. You can alternatively [connect your personal coding agent](AGENT_INTEGRATIONS.md).

### Option A: use a downloaded GGUF model

1. Open setup, or **My workspace & AI**. The app scans selected Desktop, Downloads and common model-cache folders. **Desktop/AI Models** is prioritised.
2. If a model is found, review its path. It is a candidate until generation is tested.
3. If none is found, use the download links in the app or below. Save a **single-file instruction/chat GGUF** in `Desktop/AI Models`.
4. Download a trusted [llama.cpp release](https://github.com/ggml-org/llama.cpp/releases) for your system. Extract the complete archive, including its libraries, into `Desktop/AI Models/runtime`. On macOS/Linux the `llama-server` binary must have execute permission. The in-app runner defaults to CPU.
5. Click **Scan again**, select the model and trusted runtime paths, and click **Start selected model**. The app executes the selected runtime only after this action.
6. Wait for **Model server is running**, then click **Test my model connection**. The default address is `http://127.0.0.1:8084/v1`, model name `campus-local`, with no key.
7. Enter your profile name and click **Create my workspace**, or save preferences if already set up.

Starter downloads supplied by the model publisher:

| Model | Single-file download | Publisher details |
| --- | --- | --- |
| Qwen2.5 1.5B Instruct Q4_K_M | [Download GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf?download=true), approximately 1 GB | [Model card/license](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) |
| Qwen2.5 3B Instruct Q4_K_M | [Download GGUF](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/qwen2.5-3b-instruct-q4_k_m.gguf?download=true), approximately 2 GB | [Model card/license](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF) |

These are starting points, not hardware or quality guarantees. Review the publisher's license. Embedding models such as MiniLM cannot generate resume-selection JSON. Split shards, unsupported architectures and files without a chat template are not offered as launchable candidates by the scanner.

**Scan limits:** selected folders only, nine directory levels, approximately 40,000 entries and an approximately eight-second budget. Links and common dependency folders are skipped. An incomplete-scan notice means more files may exist elsewhere. This is not a whole-disk search, antivirus check or complete model-integrity check.

**Runtime controls:** use **Stop model** before switching an app-started model. The app binds it to `127.0.0.1:8084`, uses four CPU threads and an 8192-token context, and pauses automatic application processing. Normal backend shutdown attempts cleanup; forced process termination can leave an orphan. The app does not stop a server owned by another application.

For custom context, threads, port or GPU settings, the optional launcher accepts your actual local paths:

```powershell
.\.venv\Scripts\python.exe scripts/start_local_ai.py --server "C:/AI/runtime/llama-server.exe" --model "C:/AI/chat-model.gguf"
```

On macOS/Linux use `.venv/bin/python` and native executable/model paths. Use `--help` for options. With a custom port, enter its loopback `/v1` address manually; automatic server detection probes only the default ports. An existing CML installation is not required.

### Option B: use Ollama or LM Studio

- **Ollama:** install it from [ollama.com](https://ollama.com/download), download a local text model, and keep its server running. For example, run `ollama pull qwen2.5:1.5b`. Start `ollama serve` if needed. In the app select Ollama, enter `http://localhost:11434/v1` and the exact installed model name, then test. Use `ollama list` to inspect installed names.
- **LM Studio:** install it from [lmstudio.ai](https://lmstudio.ai/download), download/load a chat model, and start the local server on port 1234. Select `http://localhost:1234/v1`, click **List server models**, select a model and test. If you enabled server authentication, enter its token in advanced connection settings.

The app detects running services. A server being stopped or absent from detection is not proof that its software or downloaded models are missing. A listed model may be unsuitable for chat; the generation test is still necessary. Choose local downloaded weights when you want inference to stay on your computer.

### Optional: use your own OpenAI or Claude API

Expand **Cloud APIs, authentication & other local servers**. Choose the provider, enter a model available to your account and your personal API key, list models if needed, then test and save.

| Provider | Base URL |
| --- | --- |
| OpenAI | `https://api.openai.com/v1` |
| Claude | `https://api.anthropic.com/v1` |

Only supported loopback endpoints and the official OpenAI/Claude API hosts are accepted. Claude uses its native Messages API. Cloud inference sends the job and resume work catalog to your provider and may incur API charges; a chat subscription does not supply API credentials. No developer fallback key is provided.

### What the connection test means

The test sends a small JSON-confirmation prompt, not a resume or application. It saves the selected connection and pauses automatic processing. Verification lives in server memory for one hour and resets after backend restart, connection/key changes or a failed retest. Setup and health routes remain accessible when the main API is gated.

Skipping the optional guide does not skip AI verification. Rules-only mode does not bypass setup. External-agent mode becomes ready after the host explicitly calls connect_workspace; this verifies a local connection, not the host model’s identity or inference quality. Passing the check proves a small generation worked at that moment; larger requests can still fail or select irrelevant facts.

## Use your personal Codex or Claude Code

Install the optional MCP dependencies, build the local plugin and load it in
your AI host. In agent mode the host's own model selects existing facts; no
separate downloaded model or provider key is required by Campus Compass.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-agent.txt
.\.venv\Scripts\python.exe scripts/build_agent_plugin.py
```

Follow [AGENT_INTEGRATIONS.md](AGENT_INTEGRATIONS.md) for Codex marketplace/MCP
registration, Claude Code plugin loading, personalization, tool workflows and
privacy boundaries. Your agent must explicitly connect before use. This is a
local desktop/CLI integration; ordinary ChatGPT web cannot reach your loopback
server. It does not create a public web plugin or unattended applying service.

## First use

1. Verify a model connection and complete your profile. The seven-step optional guide can be skipped or reopened from **Quick guide**.
2. Enter your actual facts in **Master resume**. Save skills, projects, experience, academic details, preferred roles, locations, study stage and minimum score.
3. Open **Discover jobs**, inspect source links and check the original employer's full eligibility requirements.
4. Choose **Prepare job-specific resume** or use the copilot. Preparation stores a draft; it does not apply to the employer.
5. In **My applications**, review selected facts and inclusion counts, download the resume or regenerate an unsent draft. Small models can retain too much content.
6. Apply yourself or through a connector you control. A universal browser/form-filling application bot is not included.
7. Record actual outcomes. Employer silence is never treated as rejection.

In **Appearance & readability**, choose clean white/warm paper/high contrast, reading size, comfortable/compact spacing and accent colour. Changes apply immediately and persist in that browser's localStorage. These preferences do not synchronize across devices and do not require a successful model test to adjust.

## How it works

```text
Browser: React / TypeScript + CSS
                  |
             JSON through Vite's /api proxy
                  v
FastAPI -> Pydantic validation -> SQLAlchemy -> local SQLite
   |
   +-- public-source adapters -> cached jobs -> deterministic matching
   +-- selected local/cloud model -> validated fact indices -> resume snapshot
   +-- optional owned connector -> actual receipt -> application tracking
   +-- local worker -> due refreshes and explicitly enabled processing
```

### Discovery and matching

Public-source adapters normalize listings into SQLite. Career sources refresh hourly; Remotive/Arbeitnow use longer intervals. Downloads can fail, be rate-limited or yield no student matches; the app keeps useful cached data and displays source health.

YC discovery reads the public jobs index and up to 12 linked JobPosting descriptions per refresh, prioritizing student titles. This is partial coverage; unseen cached YC listings are retained, so verify availability on the employer page. Remote OK uses its public JSON feed with source attribution and original listing links. LinkedIn and Indeed are search/import sources, not automatic scrapers. No sign-in sessions, CAPTCHA bypass, paid scraping account or platform-wide coverage is included. Use the import form for listings from other sites; copy the full requirements and select work mode/type only when explicitly stated.

Screening uses detected student/early-career and technical evidence and excludes detected senior or incompatible experience/enrollment requirements. Matching scores skill overlap plus preferred-role phrases. Employer priority changes ranking, not eligibility. This is rule-based screening, not a guarantee about CGPA, branch, country, visa or every employer requirement.

### Grounded resume selection

The backend builds explicit index/fact catalogs from the master resume. The model selects and orders indices; it does not get to create new qualifications. Local requests include a bounded JSON schema. The backend independently checks types, allowed fields, duplicate/out-of-range indices and required skill selections, then copies original facts into the result.

Contact/academic fields and the original summary remain intact. The master stays unchanged and prepared attempts retain their own snapshots and audits. External-agent selections also require a fresh context hash. Contact identity fields are excluded from the model catalog, but free-text work content can itself contain personal information.

### Application states and automation

| State | Meaning |
| --- | --- |
| Prepared | Resume ready; no application sent. |
| Simulated | Fictional demo; no company submission. |
| Queued | Attempt reserved/in progress or interrupted. |
| Tailoring failed | Model unavailable or selection invalid. |
| Needs review | Submission confirmation is uncertain; reconcile before retrying. |
| Under review | Connector-confirmed, agent-reported or manually tracked application, with its evidence source retained. |
| Interview / Offer / Rejected / Withdrawn | Outcome provided by the user, agent or authenticated status connector. |

Background processing is off unless explicitly enabled. When enabled, it checks matching jobs hourly while the backend runs and respects a batch limit. Prepare mode creates drafts; Live requires an employer-capable connector. Demo uses fictional fixtures. A failed model never silently submits the full master or switches providers. Uncertain attempts are not blindly retried.

A live connector receives the filtered resume/text/LaTeX and must return actual confirmation such as `{"submitted":true,"reference":"actual-receipt"}` with a nonblank reference. Authorization is sent only when a connector token is configured. Jobs already tracked as applied or with a later manual status are skipped by autopilot and the agent task queue. Discovery access does not grant permission or credentials to apply. An authenticated status adapter or the user supplies employer outcomes.

## Storage, privacy and configuration

- SQLite defaults to `backend/workspace.db`. Startup creates missing tables; the database persists after shutdown. Back it up before upgrades. Files are not encrypted by the application.
- `.env.example` lists configuration variables. Copy it once to private `.env` if needed. Do not publish `.env`, databases, resumes, avatars, keys or exports.
- UI-entered API keys and connector tokens stay in backend memory until restart. `PERSONAL_AI_KEY` in your own `.env` optionally persists your model key. Never share it.
- Local inference stays local when using local weights. Dependency/model downloads and public job discovery use the internet. Cloud inference and submission connectors send their documented work content to the selected service.
- `LIVE_JOBS_ENABLED=false` disables live feed downloads; `CAREER_SOURCES_ENABLED=false` disables the career-source adapters. `BACKGROUND_REFRESH_ENABLED=false` stops the worker but does not itself disable browser-triggered feed refreshes.
- `DATABASE_URL` can select another database. The default needs no PostgreSQL. The optional Compose file starts a database only, not the whole app. Changed schema columns need migrations; the original migration is not a SQLite setup command.
- This is one personal workspace, with no hosted authentication or record ownership. Keep services on loopback. Shared/public deployment requires authentication, ownership controls and suitable operational design.

## Exports and agent integration

Text exports and LaTeX/Overleaf ZIPs are available from the resume workflows. ZIPs include `main.tex` and instructions; upload manually to Overleaf, choose XeLaTeX, compile and review. The app does not compile a PDF locally or upload it automatically. Uploading a resume shares it with that service.

The local REST/OpenAPI interface is documented at **http://127.0.0.1:8000/docs**, with schema at `/openapi.json`. It includes tailoring context/preview, preparation, agent tasks and actual receipt/outcome recording. [examples/personal_agent.py](examples/personal_agent.py) is a reference client; inspect its options before use. The startup AI gate still applies. A bundled stdio MCP server and Codex/Claude Code plugin are available; see [personal AI integration](AGENT_INTEGRATIONS.md).

## Stop, restart and update

Use **Stop model** for an app-started runtime, then Ctrl+C in the backend and frontend terminals. On restart, run the same Uvicorn and `npm run dev` commands; reinstall dependencies only when needed. Start the model again and retest. Your saved database remains; session-only keys must be re-entered.

For a Git clone, back up your private database while the backend is stopped, then update from the project folder:

```sh
git pull --ff-only
```

Review release/change notes and refresh dependencies using the platform's Python command above and `npm ci`. Do not overwrite private `.env` with the example. Source ZIP users can extract a new copy and carefully transfer their private configuration/data after checking compatibility.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| `python`, `node` or `npm` is missing | Install the prerequisites, reopen the terminal and check versions. Use `py -3.12` on Windows if appropriate. |
| PowerShell blocks npm | Use `npm.cmd ci` / `npm.cmd run dev`; do not weaken system policy just to start this app. |
| Frontend loads but API fails | Backend must run on `127.0.0.1:8000`; the Vite proxy points there. Check `/api/health`. |
| Port 5173 is busy | Stop the conflicting development server or explicitly choose a different frontend port and update allowed origins if needed. |
| No model found or scan incomplete | Put a single-file chat GGUF in `Desktop/AI Models`, then scan again. A model elsewhere may be outside the search budget. |
| Runtime not found | Extract the complete trusted llama.cpp release into `Desktop/AI Models/runtime`; keep companion libraries together. |
| Model server exits or loading fails | Check RAM, runtime/processor compatibility, file integrity and local port conflicts. Download size is not required runtime memory. |
| Port 8084 is busy | Connect to the existing server if appropriate, or stop its owning application before starting another. |
| Model listed but generation fails | Select an instruction/chat model, confirm the alias/address and test actual JSON output. |
| Slow request or invalid selection | Local calls have a 90-second timeout. Try a suitable model and manageable input. Review the result; the app rejects invalid indices rather than fabricating facts. |
| App asks for AI setup again | Readiness expires and resets on restart or connection changes. Start your model and retest. |
| No jobs match | Inspect source errors, saved stage/role/location/workplace preferences and minimum score; a successful fetch can contain no suitable roles. |
| No company confirmation | A working submission connector and actual receipt are required; preparation/demo is not submission. |
| Export is not a PDF | Compile the LaTeX ZIP manually with XeLaTeX in Overleaf and review the PDF. |

## Validation and limitations

Version 1.1.0 was checked locally on **17 December 2026**: **119 backend tests passed** and the frontend production build passed. With an isolated synthetic resume/database, the downloaded Qwen2.5 1.5B Instruct Q4_K_M model passed an actual connection test, demo simulation and draft preparation. A real loopback HTTP receiver verified filtered submission payloads, receipt handling and duplicate prevention; authenticated and token-free requests are covered by regression tests. The background worker's prepare flow and batch limit are tested with a controlled model response. No real employer submission was made during release verification.

These checks establish workflow behavior, not resume relevance or universal employer compatibility. An earlier small-model example retained all supplied facts despite valid formatting/provenance. Review selections, verify employer eligibility and supply a working company connector for live applications. Claude Code execution and unattended background processing against a real employer were not exercised in this release check.

To run deterministic checks yourself:

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
npm run build
```

On macOS/Linux substitute `.venv/bin/python`. Tests isolate databases and use controlled model/source/connector responses, including a temporary loopback HTTP receiver; they do not download weights, call paid models or submit employer applications. The separate real-model integration check requires downloaded weights and a runtime. Build success does not replace a real model check or browser/accessibility testing. New runtime versions and source-site changes can affect integration behavior.

Current boundaries include bounded filesystem search, model-dependent relevance, incomplete eligibility detection, no built-in resume-PDF import/compilation, no universal employer form filler, no shared-user authentication, and no closed-browser/email/mobile alerts. Optional PostgreSQL/pgvector tooling does not add semantic matching automatically.

## Project map

| Path | Responsibility |
| --- | --- |
| `src/` | React/TypeScript UI, model setup, resume editor, applications and appearance. |
| `backend/app/main.py` | API composition, startup and local worker lifecycle. |
| `backend/app/local_ai.py` | Bounded GGUF discovery and explicitly requested runtime lifecycle. |
| `backend/app/workspace.py` | Personal preferences, model inventories, credentials and readiness. |
| `backend/app/tailoring.py` | Model calls, constrained local selection and source-fact validation. |
| `backend/app/autopilot.py` | Matching, preparation, demo and connector submission. |
| `backend/app/job_feeds.py` | Public-source caching/health and refresh policy. |
| `backend/app/application_tracking.py` | Receipts, lifecycle history and outcome tracking. |
| `backend/app/resume_latex.py` | Escaped LaTeX and ZIP generation. |
| `backend/tests/` | Isolated backend tests. |
| `scripts/start_local_ai.py` | Optional command-line GGUF launcher. |
| [LOCAL_SETUP.txt](LOCAL_SETUP.txt) | Additional local setup and API notes. |
| [changes made.txt](changes%20made.txt) | Dated implementation and validation history. |

Source: [19suri/campus-compass](https://github.com/19suri/campus-compass). License: [MIT](LICENSE). Model/runtime providers have their own licenses. Do not include private resumes, keys or database files when opening issues or contributing changes.
