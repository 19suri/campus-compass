# Campus Compass

**A personal career workspace for B.Tech students and freshers. Your model. Your data. Your next step.**

Build one complete master resume, discover student-friendly openings, prepare a job-specific resume and track applications through their outcomes. Each person runs their own local copy with their own AI or personal agent.

React + TypeScript frontend. Readable Python/FastAPI backend. SQLite by default. MIT licensed.

[Setup](#quick-start) · [Own model](#your-own-ollama-model) · [Architecture](#architecture-and-data) · [Configuration](#configuration) · [Agent tools](#personal-agents-and-company-connectors) · [Troubleshooting](#troubleshooting) · [Interview preparation](interview%20preparation.txt)

Source repository: [19suri/campus-compass](https://github.com/19suri/campus-compass).

## Features

- Master resume with projects, skills, experience, academic details and certifications.
- First-run startup, established-company or open-to-both priority.
- Custom profile photo, initials and avatar colours.
- Discovery from Internshala, Deloitte, EY, KPMG, PwC, Remotive and Arbeitnow.
- Third-year, final-semester and fresher screening with source explanations.
- Grounded tailoring through local Ollama, your compatible endpoint, your agent, or local rules.
- Job-specific text resumes and an audit of selected facts.
- Optional automatic preparation or connector-driven submission, with batch limits.
- Dashboard for drafts, under review, interviews, offers, rejections and withdrawals.
- Persistent opening notifications and optional open-browser desktop alerts.
- REST/OpenAPI tools for agents using their own model credentials.
- Optional step-by-step guide with Skip, Finish and a sidebar shortcut to reopen it.

**Personal deployment:** first-run setup personalises one local workspace. It is not hosted authentication. Keep the API on loopback. Other people clone their own copy rather than share your database or keys.

## Quick start

Requirements: Node.js 20.19+ or 22.12+, Python 3.10+, and internet access for live discovery. Docker is optional.

Clone the source first:

~~~bash
git clone https://github.com/19suri/campus-compass.git
cd campus-compass
~~~

From the project folder in PowerShell:

~~~powershell
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
~~~

In a second terminal:

~~~powershell
npm install
npm run dev -- --host 127.0.0.1
~~~

Open http://127.0.0.1:5173. API reference: http://127.0.0.1:8000/docs. Agent schema: http://127.0.0.1:8000/openapi.json.

Startup creates missing local tables and starts the worker. Data persists in the ignored backend/workspace.db. An older .env selecting PostgreSQL requires that service; remove DATABASE_URL to use SQLite.

### macOS and Linux

~~~bash
cp .env.example .env
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
~~~

Use a second terminal for the same npm commands above. Backend tests use `.venv/bin/python -m pytest backend/tests -q` on these systems.

## Your own Ollama model

1. Install Ollama from [ollama.com](https://ollama.com/download), start it, and download a model suitable for your machine.
2. Run **ollama list** for installed model names. Use **ollama serve** if its server is not already running.
3. In setup or **My workspace & AI**, choose **My model**.
4. Set **http://localhost:11434/v1** and the exact installed model name. Local Ollama needs no key.
5. Click **Test my model connection**, then save.

The app detects local models when Ollama is reachable. It does not install Ollama or download weights. Your model must return JSON selection indices. Invalid output stops the attempt rather than inventing qualifications or silently switching providers. See [Ollama's compatibility documentation](https://docs.ollama.com/api/openai-compatibility) for its endpoint format.

Save and browse before configuring a model if needed. Model-based preparation waits until your selected model is configured and running. The connection test sends a small JSON-confirmation prompt, not a resume or application. Local keyword selection remains an explicit no-AI option.

A compatible remote endpoint can use your own model and key. Native provider protocols need a compatible bridge or the external-agent workflow. UI-entered keys stay in server memory until restart; PERSONAL_AI_KEY in your own ignored .env enables persistence. No developer fallback key or repository-owner account is used.

### Change your model later

1. Open **My workspace & AI** from the sidebar.
2. Under **Bring your own intelligence**, choose the connection you want to use.
3. For another Ollama model, download it yourself first, click **Refresh installed models**, and choose it from **Installed Ollama models** or enter its exact model name. The list refresh does not download or change a model by itself.
4. For another compatible provider, update the base URL, model ID and that provider's personal API key. Do not reuse a different provider's key. A remote provider may charge your own account; local Ollama needs no key.
5. Click **Test my model connection**. Testing saves the connection and pauses built-in automatic processing, even if the test fails. It sends only a small connection-check prompt.
6. When the connection is ready, review the automatic action, re-enable background processing if wanted, and click **Save preferences**.

The saved choice is used for future tailoring and new application batches. Existing master resumes, prepared snapshots and submitted applications are unchanged. Use **My applications → Regenerate** on an unsent draft to rebuild it with your new model and current master resume. Submitted/uncertain attempts cannot be regenerated as if they were new drafts.

You can explicitly choose **Local keyword selection** to work without a model, or **My personal agent** to let your agent use its own model and schedule. A change from compatible mode to external-agent mode disables the built-in automatic processor. Instructions are also available inside the expandable **How to change my model or agent** panel in settings.

## Optional user guide

After personal setup, the app offers a six-step guide covering your workspace, master resume, model changes, discovery, tailored applications and outcome tracking. Use **Next**, **Back**, or the step indicators to explore it. **Skip guide** and the Escape key close it at any step; **Finish guide** marks it completed.

Skipping or completing the guide is remembered in the local workspace database. Saving model settings later does not reset that choice. Skipping the tour does not remove your data, change your model, enable automation or bypass initial personal setup.

Open **Quick guide** in the sidebar whenever you want to replay it. Each guide step can take you directly to its related screen. A written version is available in [docs/USER_GUIDE.md](docs/USER_GUIDE.md).

## First application workflow

1. Complete personal setup: name, avatar, employer priority and model. Without a running model, select local keyword selection to try the workflow without AI.
2. Save **Master resume**, including study stage, skills, preferred roles, locations and score threshold.
3. Open **Discover jobs** and choose a source such as Internshala or the Big Four group.
4. Read a listing and select **Prepare job-specific resume**. Preparation does not submit anything.
5. In **My applications**, download the tailored resume, inspect inclusion counts or regenerate an unsent draft.
6. Apply through your own company connector or authorised personal agent. Connector confirmations and agent-reported receipts are identified separately. Manually tracked applications also appear here.
7. Update outcomes yourself, through your agent, or through an ATS status adapter. Employer silence is never treated as rejection.

Copilot offers Prepare, Demo and Live modes. Demo processes clearly fictional fixtures and sends nothing. Existing jobs are skipped; a prepared draft can be sent later without a second model call.

## Truthful resume tailoring

The model receives a job description and an indexed catalog of existing skills, projects, experience blocks and certifications. It returns selection/order indices rather than rewritten qualifications.

The backend rejects invalid or duplicate indices, empty skill selections, unexpected fields and stale context hashes. Contact details, academic facts and the original summary stay intact. Selected content is copied from the master resume, which remains unchanged. Applications store their own snapshots and inclusion audits.

For remote models, work content and the description go to your configured provider. Contact/identity fields are excluded from the model catalog, but free-text work content may contain personal information. The company connector receives the **filtered** resume and text export, never the full stored master snapshot.

This selects and orders content rather than generating prose. Source cards may contain summaries instead of complete requirements; verify qualifications on the original page.

## Company priority and matching

Startup, established-company and open-to-both preferences affect ranking and batch order. They do not bypass match rules or hide unknown employers. Preferred classifications rank first, unknown employers next, and the other classification after that.

Big Four employers are classified as established. Others remain unknown unless the source provides a classification or you label them in Discover. Names alone do not establish startup status.

- **Third year:** technical internships/student roles without detected mandatory degree completion.
- **Final semester:** internships plus fresher/graduate roles without detected mandatory degree completion.
- **Graduated fresher:** early-career roles without detected mandatory enrollment.

Rules reject detected senior titles and mandatory experience of two or more years. They need technical and early-career evidence. Language and incomplete descriptions can cause errors; branch, batch, CGPA, visa and country requirements are not comprehensively verified.

Score:

~~~text
round(60 * matching resume skills / total resume skills)
+ 40 when a preferred role phrase matches the title
~~~

Processing also requires saved stage, role, location, workplace, active/deadline and score rules. Temporary Discover filters do not change automation's saved rules.

## Background processing and alerts

Explicitly enable processing in Workspace settings, select Prepare or Live, and choose 1-20 jobs per batch. The worker processes matching jobs hourly while the backend runs. External-agent mode uses your agent's schedule instead of built-in processing.

Live mode needs a company-capable connector. Prepare mode never contacts a company. Failed tailoring can be regenerated. Queued/uncertain live attempts need reconciliation before retrying.

Career sources are checked hourly; Remotive and Arbeitnow every six hours. The worker checks due state every minute, respects Retry-After and keeps the last successful cache on failure. Search windows are bounded. Missing entries leave Discover without deleting history; this does not prove an employer closed them.

Open Discover and the inbox poll every minute. Suitable discoveries create one durable alert per job. Desktop alerts need permission and an open tab. There is no email, mobile push or closed-browser delivery. Newly discovered does not necessarily mean newly posted.

## Personal agents and company connectors

Read [docs/AGENT_API.md](docs/AGENT_API.md) for complete contracts.

Your own agent can fetch tasks, select existing facts using its own model, preview a tailored resume and prepare an application. It can use your connector or its own authorised browser/employer tools. After an actual submission, it can report the receipt and later update outcomes.

~~~powershell
.\.venv\Scripts\python.exe examples/personal_agent.py --model YOUR_INSTALLED_MODEL
~~~

The reference client uses your local Ollama and prepares by default. Live mode requires **--mode live --allow-live** and your connector. This is a REST/OpenAPI interface; a bundled MCP server is not included.

The connector receives filtered resume JSON/text and must actually submit before returning:

~~~json
{"submitted":true,"reference":"actual-ATS-confirmation"}
~~~

An optional HTTPS SUBMISSION_STATUS_URL accepts application IDs/references and returns verified outcomes. Otherwise you or your agent update statuses. Discovery access does not supply company application credentials or universal form-filling.

## Application states

| State | Meaning |
| --- | --- |
| Prepared | Tailored resume saved; nothing submitted |
| Queued | Attempt reserved or processing interrupted |
| Simulated | Demo only |
| Tailoring failed | Model unavailable or selection invalid |
| Needs review | Submission confirmation missing; reconcile first |
| Under review | Connector submission, agent-reported receipt or manually tracked application |
| Interview / Offer / Rejected / Withdrawn | Outcome supplied by you, your agent or status connector |

Snapshots preserve what was prepared. Unique job constraints and connector idempotency keys protect against duplicates. Agent receipts are reported evidence; the app cannot independently verify actions performed outside it.

## Architecture and data

~~~text
React / TypeScript
    | HTTP JSON through the Vite development proxy
    v
FastAPI routes -> Pydantic validation -> SQLAlchemy -> local SQLite
    |                                      ^
    |                                      |
    +-- own model / own agent -> validated selection -> tailored snapshot
    +-- optional company connector -> receipt -> application lifecycle
    +-- background worker -> public sources -> jobs and new-opening inbox
~~~

The browser handles forms, filtering, avatar resizing, downloads and polling. Python handles validation, collection, screening, tailoring and persistence. A thread checks due work every minute; source downloads, application batches and status syncing have their own intervals. A process-local lock prevents overlapping source syncs.

| Table | Purpose |
| --- | --- |
| workspace_preferences | Name, avatar, employer priority, model endpoint and opt-in automation settings |
| master_resumes | Complete original resume and matching preferences |
| student_profiles | Older, separate student-information form |
| jobs | Normalised listings, source IDs and evidence metadata |
| job_feed_states | Download timestamps, cache counts, errors and retry information |
| job_notifications | Durable inbox records and read state |
| submissions | Prepared/processed resume snapshots, receipts, outcomes and event history |
| applications | Saved jobs and manually tracked applications |

The full master snapshot is retained locally for audit. Submission payloads sent to a connector contain only the filtered resume. Credentials entered through the UI never enter these database tables. Local files are not encrypted by the application; protect your device and backups.

### Discovery coverage

| Source | Collection method | Scope and caveat |
| --- | --- | --- |
| Internshala | Public computer-science job and internship cards | India-focused; summaries may omit full eligibility requirements |
| Deloitte / EY | Official RSS keyword searches | Regional/global results depend on the configured feeds; inspect location |
| KPMG | Public KGS Oracle requisitions | Covers that configured recruitment system, not every member firm |
| PwC | Public Workday search | Bounded intern/graduate/trainee results; subject to rate limits |
| Remotive | Public JSON API | Remote roles with country restrictions; public listings can be delayed |
| Arbeitnow | Public JSON API | Mainly Europe-focused; local work/enrollment requirements may apply |

Successful source fetches do not imply that every source currently has qualifying student roles. The app displays fetch times and errors, uses original listing links, and never substitutes demo jobs into normal Discover results.

## Configuration

Copy `.env.example` once and restart the backend after changing environment variables. Keep the actual `.env` private.

| Environment variable | Default or purpose |
| --- | --- |
| DATABASE_URL | Omit for local SQLite; use a SQLAlchemy URL for an optional PostgreSQL server |
| APP_ENV | development; other modes are rejected by the current personal API |
| LIVE_JOBS_ENABLED | true; false stops external source downloads |
| BACKGROUND_REFRESH_ENABLED | true; false disables the built-in worker, while browsing can still refresh due feeds |
| CAREER_SOURCES_ENABLED | true; false disables Internshala and Big Four adapters |
| PERSONAL_AI_KEY | Optional key belonging to your own compatible remote model; local Ollama needs none |
| SUBMISSION_URL | Optional fallback for your own company-capable submission connector |
| SUBMISSION_TOKEN | Optional persistent bearer token for your connector |
| SUBMISSION_STATUS_URL | Optional HTTPS adapter that returns verified employer outcomes |

Name, avatar, company labels/priority, model URL/name, batch limit and automatic mode are configured in **My workspace & AI** and saved locally. UI-entered model keys and connector tokens are session-only server memory. A workspace connector URL takes precedence over SUBMISSION_URL.

### Optional PostgreSQL

The included Compose file starts only a PostgreSQL database with the pgvector extension available:

~~~bash
docker compose up -d db
~~~

Set DATABASE_URL to `postgresql+psycopg://student_assistant:local_development_only@localhost:5432/student_assistant` for that local development service. Those example credentials are not suitable for public deployment. Compose does not containerise the frontend/backend. pgvector is optional and unused by current matching.

Startup creates missing tables, but does not alter existing columns. The original Alembic migration covers an earlier schema and is PostgreSQL-specific; complete migrations are needed before production schema evolution. Do not run the original migration as a SQLite setup step.

## API overview

| Method | Path | Purpose |
| --- | --- | --- |
| GET / PUT | /api/workspace | Read/save personal setup and preferences; secrets are not returned |
| PATCH | /api/workspace/guide | Remember that the optional guide was skipped or completed |
| PUT | /api/workspace/credentials | Set session-only personal keys/tokens |
| GET / POST | /api/workspace/local-models; /api/workspace/ai-test | Detect Ollama models; test your configured model |
| GET / PUT | /api/resume | Read/save the master resume |
| GET | /api/jobs; /api/jobs/{id} | Search/read cached student-screened listings |
| GET / POST | /api/job-feeds; /api/job-feeds/refresh | Source health; refresh due sources |
| GET | /api/jobs/{id}/tailoring-context | Job, indexed catalog, schema and context hash |
| POST | /api/jobs/{id}/tailor | Preview a grounded selection |
| GET | /api/agent/tasks | Priority-ordered tasks for your own agent |
| POST | /api/autopilot/run | Prepare, simulate or submit matching jobs |
| GET | /api/submissions; /api/application-dashboard | Attempts and unified application lifecycle |
| GET / POST | /api/submissions/{id}/resume; /api/submissions/{id}/prepare | Download tailored text; regenerate an unsent draft |
| POST | /api/submissions/{id}/record-receipt | Record your agent's actual submission receipt |
| PATCH / POST | /api/submissions/{id}/tracking; /api/submissions/sync-status | Update outcomes; ask your status adapter for updates |
| GET / PATCH / POST | /api/notifications; /api/notifications/{id}/read; /api/notifications/read-all | Notification inbox and read state |
| GET / PUT | /api/profile | Older student profile, separate from the master resume |
| GET / POST / PATCH / DELETE | /api/applications and related tracker routes | Saved jobs and manual application tracking |

The interactive `/docs` page gives the exact request schemas. `GET /api/jobs` defaults to student screening; its `audience=all` option is for feed inspection. Fictional fixtures require `include_demo=true`. External-agent requests with selections also require a fresh context hash.

## Import additional real listings

Prepare a JSON array of actual permitted listings with required fields: external_id, title, company, description, location, application_url and original_url. Both URLs must be valid HTTP/HTTPS URLs. Optional fields include requirements, work_mode, employment_type, salary, deadline and source.

~~~powershell
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe -m app.import_jobs .\jobs.json
~~~

Imports validate before writing and update repeated external IDs. They refuse to overwrite fictional fixtures. Keep personal import/export files outside commits. Imported listings enter the same student/matching rules; the importer itself does not send applications or create opening alerts.

## Repository layout

~~~text
src/
  App.tsx                    Navigation and discovery
  ResumeWorkspace.tsx        Master resume and copilot
  WorkspaceSettings.tsx      Setup, avatar, own model and automation
  ApplicationsDashboard.tsx  Outcomes and tailored exports
  Notifications.tsx          Inbox and browser alerts
  UserGuide.tsx              Optional, replayable six-step guide
  api.ts                     Typed HTTP calls
backend/app/
  main.py                    Startup and routes
  models.py / database.py    Tables and sessions
  workspace.py               Preferences and session credentials
  tailoring.py               Grounded selection and model connection
  autopilot.py               Preparation and submission
  application_tracking.py    Dashboard, receipts and lifecycle
  agent_api.py               Personal-agent tasks
  career_sources.py          Internshala and Big Four adapters
  job_feeds.py               Source cache and health
  student_rules.py           Student screening
  job_worker.py              Local scheduled processing
backend/tests/               Isolated workflow tests
examples/personal_agent.py   Your-model client
docs/AGENT_API.md            Agent and connector contracts
~~~

## Verification

~~~powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
npm run build
~~~

Tests use in-memory SQLite and mocked sources/models/connectors. No paid model or real submission is required. GitHub Actions runs tests and the frontend build. Compilation does not replace browser/visual testing or guarantee provider availability.

The latest local verification passed **57 backend tests** and built the frontend. Tests include guide persistence, stale settings saves, changing a model without rewriting existing snapshots, and refreshing installed models. Main HTTP endpoints were separately checked. A real Ollama model and company submission were not exercised in that check; their adapters are covered by mocked tests. Source availability can change.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Frontend loads but API requests fail | Start FastAPI on port 8000; Vite's /api proxy must reach it |
| Ollama unavailable or model missing | Start Ollama, inspect `ollama list`, download a model yourself and enter its exact name |
| Invalid JSON or selection error | Your model must return the four allowed index arrays; no generated qualifications are accepted |
| Source shows a failure or an empty student result set | Inspect fetch health, country and study-stage filters; current sources may have few qualifying roles |
| Preparation says a job does not match | Save a complete master resume and inspect preferred role phrases, skills, workplace, location, stage and minimum score |
| Key worked before restarting | Re-enter a session key or configure your own private environment variable |
| No company receipt or status update | Configure a company-capable submission/status adapter; the app cannot infer employer actions |
| No desktop notifications | Grant permission, keep the tab/backend running and check the in-app inbox |
| Existing database behaves differently | Check DATABASE_URL and APP_ENV; create_all does not perform column migrations |

To stop local development, use Ctrl+C in both server terminals. Your saved SQLite data remains. Do not delete or replace the database unless you intend to lose that local data.

## Publishing your copy

MIT license, contribution/security guidance, agent instructions and CI are included. Environment files, databases, private exports and source-page downloads are ignored. Inspect Git status and staged changes before your first commit.

Create a repository in your GitHub account, add its URL as your remote, then commit and push. No remote repository is created by the app. Others install their own copy and connect their own data and model.

## Boundaries and further reading

This is a single-process personal tool. Public hosting needs authentication, record ownership, shared worker coordination and current schema migrations.

Optional Docker Compose supplies PostgreSQL/pgvector. SQLite is the default. Alembic scaffolding needs current migrations. pgvector does not power today's matching. PDF exports, cross-source deduplication and universal company automation are not implemented.

See [SECURITY.md](SECURITY.md), [CONTRIBUTING.md](CONTRIBUTING.md), and [interview preparation.txt](<interview preparation.txt>) for deployment boundaries and implementation explanations.

The interview guide explains each technology's purpose, code locations, data flows, model-selection contract, startup ranking, snapshots/idempotency, outcomes, privacy, test strategy, limitations and practice interview questions.
