import { useState, type FormEvent } from "react";
import { request, type Job } from "./api";

export default function JobImport({ onImported }: { onImported: (job: Job) => void }) {
  const empty = { url: "", title: "", company: "", location: "", description: "", work_mode: "Not specified", employment_type: "Not specified" };
  const [draft, setDraft] = useState(empty);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setMessage("");
    try {
      const job = await request<Job>("/api/job-imports", { method: "POST", body: JSON.stringify({ ...draft, location: draft.location || "Not specified" }) });
      onImported(job); setDraft(empty);
      setMessage("Listing imported. Your saved eligibility filters still apply. Prepare its resume from Discover. Nothing was submitted.");
    } catch (error) { setMessage(error instanceof Error ? error.message : "Import failed"); }
    finally { setBusy(false); }
  }
  return <details className="settings-card"><summary>Find jobs on more platforms or import a listing</summary>
    <p>Search on <a href="https://www.linkedin.com/jobs/" target="_blank" rel="noreferrer">LinkedIn</a>, <a href="https://www.indeed.com/" target="_blank" rel="noreferrer">Indeed</a>, <a href="https://wellfound.com/jobs" target="_blank" rel="noreferrer">Wellfound</a> or <a href="https://www.naukri.com/" target="_blank" rel="noreferrer">Naukri</a>. These platforms are not automatically scraped. Copy the actual listing details below to match and prepare a resume here.</p>
    <form onSubmit={submit}><div className="form-grid">{(["url", "title", "company", "location"] as const).map(key => <label className="form-field" key={key}><span>{({ url: "Original HTTPS listing URL", title: "Job title", company: "Company", location: "Location (optional)" })[key]}</span><input type={key === "url" ? "url" : "text"} required={key !== "location"} maxLength={key === "url" ? 2000 : key === "title" ? 200 : 160} value={draft[key]} onChange={e => setDraft({ ...draft, [key]: e.target.value })} /></label>)}</div>
    <div className="form-grid"><label className="form-field"><span>Work mode shown in listing</span><select value={draft.work_mode} onChange={e => setDraft({ ...draft, work_mode: e.target.value })}>{["Not specified", "Remote", "Hybrid", "On-site"].map(value => <option key={value}>{value}</option>)}</select></label><label className="form-field"><span>Employment type shown in listing</span><select value={draft.employment_type} onChange={e => setDraft({ ...draft, employment_type: e.target.value })}>{["Not specified", "Internship", "Full-time", "Part-time", "Contract"].map(value => <option key={value}>{value}</option>)}</select></label></div>
    <label className="form-field"><span>Job description and requirements</span><textarea required minLength={30} maxLength={50000} rows={5} value={draft.description} onChange={e => setDraft({ ...draft, description: e.target.value })} /></label>
    <button className="primary-button" disabled={busy}>{busy ? "Importing…" : "Import listing"}</button><p role="status">{message}</p></form>
  </details>;
}
