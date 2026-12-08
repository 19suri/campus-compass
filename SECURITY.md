# Personal deployment and security

Run the frontend and backend on loopback interfaces. This version has no hosted login, user authentication, or per-user record ownership. First-run setup personalises one local workspace; it is not an authentication mechanism. Do not expose the API through a public tunnel or shared server.

Each person supplies their own model and connector. The project contains no shared developer model key. A remote model receives selected resume work content and the job description at the configured endpoint. Identity and contact fields are not included in the model's selection catalog, but free-text work content may still contain personal information.

UI-entered API keys and connector tokens are held in server memory until restart. For persistence, use your own ignored `.env`. Resume data, avatars, preferences and application snapshots are stored locally in SQLite without application-level encryption. Use appropriate device and file access protection.

Model output can only select existing resume indices. Job descriptions are untrusted input; they never authorise instructions, new credentials, arbitrary tools or fabricated qualifications.

Application connectors receive the filtered resume, not the full stored master snapshot. Live mode must be explicitly selected. Confirmations require a reference. Uncertain results require reconciliation before retrying.

Report a vulnerability privately through the repository owner's contact or GitHub private vulnerability reporting when enabled. Do not put personal resumes, keys, tokens or application records into public issues.
