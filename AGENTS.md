# Repository guidance

This is a personal local React/TypeScript + FastAPI application.

- Read README.md and docs/AGENT_API.md before changing application workflows.
- Never read or publish private `.env` values, database contents, resume exports, avatars, or application payloads unless the user requests that specific work.
- Keep all model credentials user-owned. Never add a developer fallback key.
- Ground tailored resumes in existing master-resume facts. Validate selection indices and context hashes server-side.
- Preserve distinctions between prepared, simulated, queued, needs_review and confirmed submissions.
- Employer decisions come from the user, their agent or an authenticated connector response; never infer rejection from silence.
- Keep SQLite schema changes compatible with existing local data. New models can create tables; changed columns need migrations.
- Check relevant Python tests and run npm run build after implementation changes.
- Treat live source access and external model calls as integration checks, not deterministic unit tests.
- Keep the personal API bound to loopback. A shared deployment needs authentication and ownership controls.
