# Contributing

Campus Compass is a personal local career tool. Each installation owns its data, model connection and connector credentials.

## Development

Follow the setup in README.md. Use a separate test database and mocked provider/model responses. Never submit applications or call paid models from automated tests.

Before proposing a change, run:

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
npm run build
```

## Contribution expectations

- Keep the Python backend understandable and the source adapters separate from matching logic.
- Preserve grounded tailoring: selection indices may reference only existing resume facts.
- Distinguish prepared, simulated, uncertain and confirmed submissions.
- Keep credentials out of response bodies, logs, database payloads and commits.
- Add meaningful tests when changing submission, matching or credential handling.
- Describe any provider-specific coverage limits and new external requests.
- Avoid changing existing local data or enabling live automation during development.

Do not include `.env`, databases, avatars, resumes, application payloads or source-page downloads in a pull request. The repository's Git ignore rules exclude these local artifacts.
