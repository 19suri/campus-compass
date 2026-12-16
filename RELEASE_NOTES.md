# Campus Compass 1.1.0

Released 17 December 2026.

This release verifies local-AI autopilot preparation and the submission connector workflow, and fixes failures found during testing. It includes the personal Codex/Claude Code MCP integration, local model setup, grounded resume selection and customizable interface already available on the main branch.

## Fixes

- Autopilot and personal-agent tasks skip jobs already tracked as applied, interviewed or otherwise progressed beyond saved. This prevents reapplying to manually tracked applications.
- Connectors without a token no longer receive an invalid empty `Bearer` header. Submission and status requests include authorization only when configured.
- Whitespace-only connector receipt references are treated as uncertain (`needs_review`), rather than confirmed submissions. Valid references are trimmed.
- Closed listings now explain why an explicit autopilot request is blocked.
- Frontend package, backend API and both plugin manifests report version 1.1.0.

## Verification

- **119 backend tests passed**, including 10 new regression cases for manual duplicates, HTTP submission with/without authentication, status authentication, blank receipts, listing eligibility and the worker's prepare/batch-limit behavior.
- **Frontend production build passed** (`npm run build`).
- Actual downloaded **Qwen2.5 1.5B Instruct Q4_K_M** inference passed the connection test, demo simulation and preparation on isolated synthetic data. Demo took about 9.6 seconds and draft preparation about 8.8 seconds on the test computer; these are observations, not performance guarantees.
- A real loopback HTTP receiver confirmed one filtered test submission, accepted a valid synthetic receipt and rejected a blank receipt as uncertain. Repeated runs sent no additional requests; a manually tracked application was skipped. The master resume remained unchanged.
- **No real employer applications were submitted during release verification.** Synthetic receiver receipts are test evidence only.

## Install or upgrade

Follow the [README installation instructions](README.md#install). Existing installations can stop their servers, back up their private SQLite database, fetch this release, run `npm ci` and install `requirements.txt`, then restart both servers. No database schema migration is needed for this release. Restarting requires reconnecting the personal agent or testing the model again; session-only credentials must be re-entered.

For Codex/Claude Code, generate a fresh local plugin package as described in [AGENT_INTEGRATIONS.md](AGENT_INTEGRATIONS.md). Generated packages contain machine-specific paths and are intentionally excluded from release files.

## Practical limits

Prepare creates an unsent draft; demo is a simulation. Live mode requires an employer-capable submission connector and a nonblank confirmation reference. A local receiver test does not establish compatibility with every company's application system. Employer outcomes require actual evidence from the user, agent or connector.

The worker's background prepare flow is covered with controlled inference; unattended real-employer processing was not exercised. External-agent mode is driven by the connected agent and does not use the built-in automatic worker. Claude Code host execution was not tested. Model relevance and employer eligibility still need review; installation on other operating systems was not verified in this release check.
