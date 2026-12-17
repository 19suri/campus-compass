# Local benchmark — 18 December 2026

Measured on Windows, Python 3.13.11, 12 logical CPUs. These are local prototype measurements, not production or multi-user capacity claims.

| Operation | Median | p95 |
| --- | ---: | ---: |
| Match 1,000 synthetic jobs in memory | 125.09 ms | 176.13 ms |
| Discover API returning 1,000 synthetic jobs | 125.09 ms | 258.16 ms |
| Match API scoring/ranking/returning 1,000 synthetic jobs | 874.71 ms | 1,333.76 ms |
| Prepare one resume with deterministic rules, in a 1,000-job database | 52.40 ms | 82.30 ms |

Each operation used 5 warmups followed by 30 sequential samples in one process. p95 is the nearest-rank 95th percentile. The synthetic resume has 10 skills, 2 projects and 2 experience blocks; all jobs share an internship template. Data is stored in isolated in-memory SQLite. API timings include FastAPI TestClient and serialization overhead, but exclude real HTTP transport, browser rendering, disk database I/O and the AI setup gate. CPU model, memory capacity and competing workloads were not controlled, so results will vary.

Resume preparation here uses local rules, **not an AI model**. It includes request handling, eligibility/matching, selecting existing facts and saving a prepared snapshot. It submits nothing externally. These results do not establish AI inference latency, resume quality, ATS scores, interview rates, scraping reliability or employer submission success.

Additional validation on the same date:

- **128 backend tests passed** in 11.98 seconds, with one dependency deprecation warning. This is a test count, not code coverage or a real-world success rate.
- **Production frontend build passed.** Main JavaScript: 331.13 kB raw / 99.36 kB gzip; CSS: 44.34 kB raw / 9.89 kB gzip (Vite-reported decimal sizes). These are transfer sizes, not page load times. Vite's build phase took 5.36 seconds, excluding TypeScript and process startup.
- Earlier live source checks on 18 December parsed **100 Remote OK listings** and **one YC job description** from a 20-link public index. This is a single integration observation, not sustained throughput or a guarantee of student eligibility. LinkedIn and Indeed use manual search/import, not automatic scraping.

## Reproduce

Install the project dependencies, then run from the repository root:

```powershell
.\.venv\Scripts\python.exe scripts/benchmark.py
.\.venv\Scripts\python.exe -m pytest backend/tests -q
npm.cmd run build
```

The benchmark prints JSON and uses synthetic data only. It overrides the database with in-memory SQLite and disables external discovery and submission services before loading the app. It does not read the personal workspace database or call a model/provider/connector.

## Suggested public claim

“Built Campus Compass, a local React/TypeScript + FastAPI career workspace with grounded resume tailoring and application tracking. Validated with 128 passing backend tests. In a synthetic local benchmark, the matching engine evaluated 1,000 jobs in approximately 125 ms median; the complete scoring/ranking API returned those matches in approximately 875 ms median. AI inference and external services are excluded.”
