# Your personal AI in Campus Compass

Use your Codex or Claude Code session to reason about jobs and select facts from
your resume. A local MCP bridge exposes the workspace's validated tools; it
does not copy a ChatGPT/Claude login cookie or require another API key.

The existing local model and direct OpenAI/Claude API options remain available.
In personal-agent mode, you do not need a separate GGUF/Ollama model to unlock
the workspace. Your host/model sees the resume/context you request through its
tools, subject to that host's privacy and billing settings. Local storage alone
does not mean the AI host performs inference locally.

## Build the local plugin

Start the FastAPI backend as described in [README.md](README.md). From the project
folder, use the same virtual environment for the optional bridge dependencies
and the builder:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-agent.txt
.\.venv\Scripts\python.exe scripts/build_agent_plugin.py
```

macOS/Linux: substitute `.venv/bin/python`. The MCP SDK v1 maintenance line is
explicitly pinned below v2. The plugin server runs as a stdio process and calls
only the HTTP loopback API. No MCP HTTP port is exposed.

The builder creates `.local/campus-compass-plugin/` containing:

```text
.agents/plugins/marketplace.json       Codex local marketplace
.claude-plugin/marketplace.json        Claude Code local marketplace
plugins/campus-compass/
  .codex-plugin/plugin.json
  .claude-plugin/plugin.json
  .mcp.json                           Your interpreter and server paths
  server.py
  skills/campus-compass/SKILL.md
```

Generated paths are private to your machine and ignored by Git. The builder
never replaces an existing output directory; use `--output .local/plugin-v2`
for a rebuild. Keep the generated folder in place. Regenerate after moving the
checkout/interpreter. `--api-url http://127.0.0.1:8001` supports another local
instance; remote origins, credentials and arbitrary URL paths are refused.

## Codex

With a current local Codex client:

```sh
codex plugin marketplace add ./.local/campus-compass-plugin
codex plugin add campus-compass@campus-compass-local
```

Start a new Codex session after installation so its tools and skill are loaded.
Client capabilities vary; check `codex plugin --help`. If plugin installation
is unavailable in your client, register the stdio MCP server directly instead
using absolute paths to your Python interpreter and `integrations/mcp_server.py`:

```sh
codex mcp add campus-compass -- /absolute/path/to/python /absolute/path/to/campus-compass/integrations/mcp_server.py
```

On Windows, quote paths containing spaces and use `.venv/Scripts/python.exe`.
Use either the plugin or direct registration to avoid duplicate tool sets.
The plugin includes workflow instructions; direct MCP registration supplies
server instructions and tools but not the bundled skill.

## Claude Code

For a local session, load the generated plugin directly:

```sh
claude --plugin-dir .local/campus-compass-plugin/plugins/campus-compass
```

Or install it from its local marketplace using Claude Code's `/plugin` commands:

```text
/plugin marketplace add ./.local/campus-compass-plugin
/plugin install campus-compass@campus-compass-local
```

Approve the local MCP server using the host's normal controls. If available,
`claude plugin validate .local/campus-compass-plugin/plugins/campus-compass`
checks the host manifest. Host installation/validation requires Claude Code;
the project does not install it or manage the user's provider sign-in.

## Link and personalize

In your host, ask:

> Connect my Campus Compass workspace using my personal agent. Read my career
> goals and resume, ask for missing eligibility details, and prepare matching
> internships using only my existing facts. Do not submit until authorized.

The host calls `connect_workspace(client="codex")` or `client="claude-code"`.
This explicit handshake selects external-agent mode, pauses built-in application
automation and enables the workspace for one hour. Restart/expiry/disconnect
requires reconnecting. This is a local connection/readiness signal, not verified
provider identity, evidence of a completed AI inference or shared-user authentication.

In **My workspace & AI**, choose **Use my personal agent** to see connection
status and installation steps. Browser selection alone does not connect a host.
Save career goals/employer priority there, or ask your host to use `personalize`.
Save factual academic details and matching preferences with `update_resume`.
No relational schema changes are needed; new preferences live in existing JSON.

## What the tools do

| Tools | Purpose |
| --- | --- |
| `connect_workspace`, `disconnect_workspace`, `get_workspace` | Explicit session readiness and filtered preferences. |
| `get_resume`, `update_resume`, `personalize` | User-authorized facts and career goals. |
| `find_jobs`, `refresh_jobs`, `get_tasks` | Discovery and matching tasks. |
| `get_tailoring_context`, `preview_resume` | Current catalogs, hashes and validated selections. |
| `prepare_application`, `regenerate_draft`, `get_tailored_resume` | Unsent draft preparation and review. |
| `list_applications` | Lifecycle metadata without full stored resume payloads. |
| `submit_prepared_application` | Authorized connector submission of an existing prepared draft. |
| `record_submission_receipt`, `update_application_outcome` | Actual external submission evidence and user/source-reported outcomes. |

The AI selects indices; the backend validates source facts, uniqueness, bounds
and context hashes. A modified master requires a fresh context. The tool's
confirmation flag is a guard, not proof that the user authorized a submission.
Live connector success requires an actual receipt. An agent-reported receipt
remains labelled separately. Never mark a draft/opened form as submitted or
infer rejection from silence.

The plugin cannot invent missing work authorization, availability or employer
answers. Logged-out pages, CAPTCHAs, missing required answers or uncertain
receipts can block submission. Resume preparation can continue where useful.
It is not a universal employer form filler or an unattended scheduler: the
agent acts while its host session runs and follows host approval rules.

## ChatGPT and deployment boundaries

Local Codex clients and supported desktop surfaces can launch stdio MCP tools.
Ordinary ChatGPT web cannot reach this private loopback backend. A web-accessible
plugin requires a separately secured remote deployment and appropriate host
registration; that is not included. Do not expose the unauthenticated personal
API through a public tunnel to bypass this limitation.

The app never reads model credentials from other installed apps. Host account
setup remains with the user. This repository packages local integrations, not
a publicly listed OpenAI/Anthropic marketplace app.

## Verification

Run `python -m pytest backend/tests -q` in the environment after installing both
requirements files, then `npm run build`. Optional MCP tests are skipped if its
SDK is not installed; CI installs it. Tests cover external-agent readiness,
selection validation, submission guards and generated paths, using isolated
databases. A real stdio client test can separately initialize the server,
list tools, connect, preview and prepare permitted facts.

Official references: [Codex plugin packaging](https://developers.openai.com/plugins/build/plugins),
[Codex MCP](https://developers.openai.com/codex/mcp),
[Claude Code plugin reference](https://code.claude.com/docs/en/plugins-reference),
[MCP Python SDK v1](https://py.sdk.modelcontextprotocol.io/v1/).

Local verification on 17 December 2026 initialized 18 MCP tools, linked agent mode,
imported a permitted resume and validated/refreshed unsent drafts. Codex plugin
installation was exercised locally. Claude Code was not installed on that device;
its package shape and shared MCP bridge were checked, not a live Claude session.
