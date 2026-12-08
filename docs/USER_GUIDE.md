# Campus Compass user guide

Use this as a reference whenever you need it. The app also provides an optional six-step tour after personal setup: skip it at any time and reopen it from **Quick guide** in the sidebar.

## 1. Personalise your workspace

Open **My workspace & AI** to change your display name, photo, initials colour and employer preference. Choose startups, established companies or both. Priority affects ranking and application batch order; it does not bypass student or matching requirements. Unknown employers remain visible and can be labelled in Discover.

This is one local workspace, not a hosted account or a shared login. Your photo, resume and application history belong to this installation.

## 2. Save your master resume

In **Master resume**, add your contact details, B.Tech/B.E. branch, college, graduation batch and study stage. Include skills, projects, internships, coursework and achievements. Prior full-time employment is optional.

Save preferred roles, locations, work mode and minimum match score. Save changes before leaving the form. Third-year screening favours internships/student opportunities; final-semester and fresher stages can also include appropriate graduate or junior roles.

## 3. Set up or switch your own model

### Another local Ollama model

1. Install/start Ollama and download the model you want on your own machine. Choose one appropriate for your hardware; model files are not bundled with this repository.
2. Open **My workspace & AI → Bring your own intelligence**.
3. Choose **My model** and use the local base URL **http://localhost:11434/v1**.
4. Click **Refresh installed models**, then choose the model's exact name from the installed list. You can also type the exact name into **Your model name**.
5. Click **Test my model connection**. Local Ollama needs no key. Your model must return valid JSON selection indices.
6. Review automation settings and click **Save preferences**.

Refreshing the list only reads what is installed. It does not download a model, select one for you, or send a resume. A connection test sends a small check prompt rather than a resume or application. Testing saves the connection and pauses automatic processing; re-enable it and save only when ready.

### Another compatible provider

Choose **My model**, enter that provider's compatible API base URL and model ID, and supply your own key for that provider. Never reuse an unrelated provider's key. Test the connection, review automation and save.

Only compatible chat-completions endpoints are supported directly. A provider with a different native API needs a bridge or your own external agent. Remote model usage belongs to your own provider account, and work content can be sent to that configured endpoint when tailoring.

Session keys disappear on backend restart. For persistence, use your private environment file. Do not publish your key, resume, avatar or local database.

### No model or a different personal agent

Choose **Local keyword selection** to prepare with deterministic local selection and no AI service. Choose **My personal agent** to let your own agent select existing facts and control its schedule through the [agent API](AGENT_API.md). External-agent mode disables built-in automatic processing.

### What a model change affects

Future tailoring uses the newly saved connection. Your master resume, old prepared snapshots and submitted application records remain unchanged. To use the new model for an existing **unsent** draft, open **My applications → Regenerate**. Submitted or uncertain attempts need their recorded lifecycle and cannot be silently recreated.

## 4. Discover suitable openings

Search by role/company, and filter by study stage, opportunity, source, location and workplace. Internshala and Big Four monitoring are included alongside international feeds. Check the original listing for degree, branch, batch, country, enrollment and work-authorisation requirements.

Source fetch times/errors are shown. Source refreshes are periodic, and open Discover polls the local database every minute. A source can be working while having no currently suitable jobs. The bell stores suitable newly discovered openings; desktop alerts are optional and require permission and an open tab.

## 5. Prepare and apply

Select **Prepare job-specific resume** on a matching listing, or use **Application copilot**. Your configured model/agent or local rules selects existing facts; no qualification should be invented. Review the text export and inclusion audit in **My applications**.

- **Prepare:** saves a tailored resume; no company application is sent.
- **Demo:** processes fictional fixtures and sends nothing.
- **Live:** uses your own configured company-capable connector and needs a receipt.
- **External agent:** your agent can apply through its own authorised tools, then report the actual receipt.

Enable background processing only when you want it. Select its action and batch limit. An unavailable model or invalid output records a failure rather than silently using another provider or sending the unfiltered master.

## 6. Track outcomes

**My applications** separates ready drafts, processing/uncertain attempts, applications under review, interviews, offers, rejections and withdrawals. Manually tracked applied jobs also appear here.

Outcomes come from you, your own authorised agent or your optional ATS status connector. No employer response is not proof of rejection. Check original receipts before retrying an uncertain submission.

## Skip or reopen the tour

Choose **Skip guide** or press Escape to close the tour. Choose **Finish guide** when done. The app remembers this choice locally; later settings saves do not reset it. Use **Quick guide** to replay any step. Closing a replay does not erase an earlier completed status.

You can skip the tour without losing data or changing any setting. Basic first-run personal setup is separate from this optional guide.

For installation, environment variables, troubleshooting and hosting limits, read the [README](../README.md).
