import { useEffect, useState } from "react";
import { ArrowUpRight, Check, Download, FileText, RefreshCw, Search, Send, X } from "lucide-react";
import { api, request, downloadFile, type ApplicationItem } from "./api";

const labels: Record<string, string> = { prepared: "Ready to apply", under_review: "Under review", interview: "Interviewing", offer: "Offer received", rejected: "Rejected", withdrawn: "Withdrawn", queued: "Processing", simulated: "Demo only", needs_review: "Submission needs checking", tailoring_failed: "Tailoring needs attention" };
const outcomes = ["under_review", "interview", "offer", "rejected", "withdrawn"];

export default function ApplicationsDashboard() {
  const [items, setItems] = useState<ApplicationItem[]>([]);
  const [filter, setFilter] = useState("all");
  const [query, setQuery] = useState("");
  const [includeDemo, setIncludeDemo] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [selected, setSelected] = useState<ApplicationItem | null>(null);
  const [notes, setNotes] = useState("");
  async function refresh() { setItems(await api.getDashboard()); }
  useEffect(() => {
    let active = true;
    const poll = () => api.getDashboard().then(rows => { if (active) setItems(rows); }).catch(reason => { if (active) setError(reason.message); });
    void poll(); const timer = window.setInterval(poll, 60000);
    return () => { active = false; window.clearInterval(timer); };
  }, []);
  async function action(run: () => Promise<unknown>, message: string) {
    setBusy(true); setError(""); setNotice("");
    try { await run(); await refresh(); setNotice(message); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Could not update applications."); }
    finally { setBusy(false); }
  }
  async function updateStatus(item: ApplicationItem, status: string, newNotes = item.notes) {
    await action(() => item.kind === "manual"
      ? api.updateApplication(item.id, (status === "under_review" ? "applied" : status) as Parameters<typeof api.updateApplication>[1], newNotes)
      : request(`/api/submissions/${item.id}/tracking`, { method: "PATCH", body: JSON.stringify({ status, notes: newNotes }) }), "Application status updated.");
  }
  const real = items.filter(item => item.status !== "simulated");
  const sent = real.filter(item => item.transport_status === "submitted" || item.kind === "manual");
  const visible = items.filter(item => (includeDemo || item.status !== "simulated") && (filter === "all" || item.status === filter) && `${item.title} ${item.company}`.toLowerCase().includes(query.toLowerCase()));
  return <section className="page-container applications-page">
    <div className="page-heading"><div><div className="eyebrow">EVERY STEP, IN ONE PLACE</div><h1>Your next chapter, <span className="serif-accent">in motion.</span></h1><p className="page-subtitle">Job-specific resumes, confirmed applications, and the decisions that follow.</p></div><button className="profile-shortcut" disabled={busy} onClick={() => action(() => request("/api/submissions/sync-status", { method: "POST" }), "Employer statuses checked through your status connector.")}><RefreshCw size={15} /> Sync employer updates</button></div>
    {error && <div role="alert" className="flash-message error-message">{error}</div>}{notice && <div role="status" className="flash-message success-message">{notice}</div>}
    <div className="application-metrics">{[["Prepared resumes", real.filter(item => item.status === "prepared").length], ["Applications sent", sent.length], ["In progress", sent.filter(item => ["under_review", "interview"].includes(item.status)).length], ["Offers", sent.filter(item => item.status === "offer").length]].map(([label, value]) => <div key={label}><strong>{value}</strong><span>{label}</span></div>)}</div>
    <div className="application-explainer"><Check size={17} /><span>Prepared means no application was sent. Employer outcomes update when you, your personal agent, or your ATS connector provides them.</span></div>
    <div className="application-toolbar"><label className="search-box"><Search size={17} /><input aria-label="Search applications" value={query} onChange={event => setQuery(event.target.value)} placeholder="Search role or company" /></label><select aria-label="Application status filter" value={filter} onChange={event => setFilter(event.target.value)}><option value="all">All activity</option>{Object.entries(labels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select><label className="demo-toggle"><input type="checkbox" checked={includeDemo} onChange={event => setIncludeDemo(event.target.checked)} /> Show demo records</label></div>
    <div className="application-list">{visible.map(item => <article className="application-card" key={`${item.kind}-${item.id}`}><div className="application-card-main"><span className="company-monogram">{item.company[0]}</span><div><h2>{item.title}</h2><p>{item.company} · {item.location}</p><small>{new Date(item.created_at).toLocaleDateString()} · {item.kind === "manual" ? "Manually tracked" : item.tailoring?.method === "personal_ai" ? "Tailored by your model" : item.tailoring?.method === "personal_agent" ? "Tailored by your agent" : "Local resume selection"}</small></div><span className={`pipeline-status ${item.status}`}>{labels[item.status] || item.status}</span></div><p className="application-note">{item.notes || item.message}</p><div className="application-card-actions"><a href={item.url} target="_blank" rel="noreferrer">Original listing <ArrowUpRight size={14} /></a>{item.tailoring && <><a href={`/api/submissions/${item.id}/resume`} download><Download size={14} /> Tailored text</a><button className="text-button" disabled={busy} onClick={() => action(() => downloadFile(`/api/submissions/${item.id}/resume?format=tex`, `tailored-resume-${item.id}.tex`), "Job-specific LaTeX downloaded from this application's snapshot.")}><Download size={14} /> LaTeX</button><button className="text-button" disabled={busy} onClick={() => action(() => downloadFile(`/api/submissions/${item.id}/resume?format=zip`, `tailored-resume-${item.id}.zip`), "Overleaf ZIP downloaded. Upload it to Overleaf and compile with XeLaTeX; review the PDF before applying.")}><Download size={14} /> Overleaf ZIP</button></>}<button className="text-button" onClick={() => { setSelected(item); setNotes(item.notes); }}>View details</button>{(item.status === "prepared" || item.status === "tailoring_failed") && <button className="text-button" disabled={busy} onClick={() => action(() => request(`/api/submissions/${item.id}/prepare`, { method: "POST", body: "{}" }), "Job-specific resume regenerated. Nothing was submitted.")}><RefreshCw size={13} /> Regenerate</button>}{item.status === "prepared" && <button className="primary-button compact-button" disabled={busy} onClick={() => action(() => request("/api/autopilot/run", { method: "POST", body: JSON.stringify({ mode: "live", job_id: item.job_id }) }), "Connector processing finished. Check the recorded receipt and status.")}><Send size={13} /> Submit through connector</button>}{(item.transport_status === "submitted" || item.kind === "manual") && <select disabled={busy} aria-label={`Update status for ${item.title}`} value={item.status} onChange={event => updateStatus(item, event.target.value)}>{outcomes.map(status => <option key={status} value={status}>{labels[status]}</option>)}</select>}</div></article>)}</div>
    {!visible.length && <div className="empty-state application-empty"><FileText size={28} /><strong>Your application story starts here</strong><span>Prepare a tailored resume from Discover or run your application copilot. Jobs you mark as applied in the manual tracker also appear here.</span></div>}
    {selected && <div className="modal-backdrop"><section className="application-modal" role="dialog" aria-modal="true" aria-label="Application details"><div className="notification-heading"><div><h2>{selected.title}</h2><p>{selected.company}</p></div><button className="icon-button" aria-label="Close application details" onClick={() => setSelected(null)}><X size={19} /></button></div><span className={`pipeline-status ${selected.status}`}>{labels[selected.status] || selected.status}</span>{selected.reference && <p className="receipt-reference">Confirmation: {selected.reference}</p>}{selected.tailoring && <div className="tailoring-audit"><h3>What your tailored resume includes</h3>{Object.entries(selected.tailoring.audit).map(([name, count]) => <span key={name}>{name}: {count.included} / {count.available}</span>)}</div>}<label className="form-field"><span>Your application notes</span><textarea rows={4} value={notes} onChange={event => setNotes(event.target.value)} /></label>{(selected.transport_status === "submitted" || selected.kind === "manual") && <button className="primary-button" disabled={busy} onClick={async () => { await updateStatus(selected, selected.status, notes); setSelected(null); }}>Save notes</button>}<h3>Activity timeline</h3>{selected.events.length ? selected.events.map((event, index) => <p className="timeline-event" key={index}><strong>{labels[event.status] || event.status}</strong><span>{new Date(event.at).toLocaleString()} · {event.source}</span></p>) : <p className="application-note">{selected.message}</p>}</section></div>}
  </section>;
}
