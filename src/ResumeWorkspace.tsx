import { useEffect, useState } from "react";
import { ArrowRight, Check, Download, FileText, Plus, Sparkles, Trash2 } from "lucide-react";
import { request, downloadFile } from "./api";

type Project = { name: string; description: string; technologies: string; url: string };
type Resume = {
  name: string; email: string; phone: string; portfolio: string; summary: string;
  education: string; experience: string; certifications: string; skills: string[];
  projects: Project[]; preferred_roles: string[]; locations: string[];
  work_mode: string; minimum_score: number;
  degree_program: string; student_stage: string; college: string; branch: string;
  graduation_year: number | null; cgpa: number | null;
};
type Match = { job_id: number; title: string; company: string; location: string; work_mode: string;
  score: number; matched_skills: string[]; eligible: boolean; reasons: string[]; is_fictional: boolean;
  student_fit: { label: string; reason: string } };
type Submission = { id: number; title: string; company: string; status: string; score: number;
  message: string; created_at: string; payload: unknown };
const blank: Resume = { name: "", email: "", phone: "", portfolio: "", summary: "", education: "",
  experience: "", certifications: "", skills: [], projects: [], preferred_roles: [], locations: [], work_mode: "Any", minimum_score: 45,
  degree_program: "B.Tech", student_stage: "final_semester", college: "", branch: "", graduation_year: null, cgpa: null };
const split = (text: string) => text.split(",").map(s => s.trim()).filter(Boolean);
function download(filename: string, content: string, type = "text/plain") {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const link = document.createElement("a"); link.href = url; link.download = filename; link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export default function ResumeWorkspace({ view }: { view: "resume" | "autopilot" }) {
  const [resume, setResume] = useState<Resume>(blank);
  const [matches, setMatches] = useState<Match[]>([]);
  const [submissions, setSubmissions] = useState<Submission[]>([]);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [dirty, setDirty] = useState(false);
  const [mode, setMode] = useState("prepare");
  async function refresh() {
    const [m, s] = await Promise.all([request<Match[]>("/api/matches"), request<Submission[]>("/api/submissions")]);
    setMatches(m); setSubmissions(s);
  }
  useEffect(() => {
    let active = true;
    Promise.all([request<Resume>("/api/resume"), request<Match[]>("/api/matches"), request<Submission[]>("/api/submissions")])
      .then(([r, m, s]) => { if (active) { setResume(r); setMatches(m); setSubmissions(s); } })
      .catch(e => { if (active) setError(e.message); }).finally(() => { if (active) setBusy(false); });
    return () => { active = false; };
  }, []);
  function update<K extends keyof Resume>(key: K, value: Resume[K]) {
    setResume(r => ({ ...r, [key]: value })); setDirty(true); setNotice("");
  }
  async function save(event: React.FormEvent) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      await request("/api/resume", { method: "PUT", body: JSON.stringify(resume) });
      setDirty(false); await refresh(); setNotice("Master resume saved. Your matches are up to date.");
    } catch (e) { setError(e instanceof Error ? e.message : "Save failed"); }
    finally { setBusy(false); }
  }
  async function run() {
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await request<{ created: number; outcomes: Record<string, number> }>("/api/autopilot/run", { method: "POST", body: JSON.stringify({ mode }) });
      await refresh(); setNotice(`${result.created} jobs processed: ${Object.entries(result.outcomes).filter(([, count]) => count > 0).map(([status, count]) => `${count} ${status.replaceAll("_", " ")}`).join(", ") || "no new attempts"}. Existing sent or uncertain attempts are skipped; live mode also sends eligible prepared drafts. See My applications for details.`);
    } catch (e) { setError(e instanceof Error ? e.message : "Run failed"); }
    finally { setBusy(false); }
  }
  async function exportLatex(format: "tex" | "zip") {
    setBusy(true); setError(""); setNotice("");
    try {
      await downloadFile(`/api/resume/latex?format=${format}`, `master-resume.${format}`, { method: "POST", body: JSON.stringify(resume) });
      setNotice("Exported your current resume. Upload the ZIP to an Overleaf project and select XeLaTeX, then compile and review the PDF. Your saved master was not changed.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "LaTeX export failed."); }
    finally { setBusy(false); }
  }
  function exportResume() {
    download("master-resume.txt", [resume.name, [resume.email, resume.phone, resume.portfolio].filter(Boolean).join(" | "),
      "\nSUMMARY", resume.summary, "\nSKILLS", resume.skills.join(", "), "\nEXPERIENCE", resume.experience,
      "\nPROJECTS", ...resume.projects.map(p => `${p.name}\n${p.description}\n${p.technologies}\n${p.url}`),
      "\nEDUCATION", `${resume.degree_program} ${resume.branch} | ${resume.college} | ${resume.graduation_year || "Graduation year not set"}`,
      resume.student_stage.replaceAll("_", " "), resume.cgpa === null ? "" : `CGPA: ${resume.cgpa}/10`, resume.education, "\nCERTIFICATIONS", resume.certifications].join("\n"));
  }
  const textField = (key: "name" | "email" | "phone" | "portfolio" | "summary" | "education" | "experience" | "certifications" | "branch" | "college", label: string, placeholder: string, multiline = false) => (
    <label className={`form-field ${multiline ? "full-width" : ""}`}><span>{label}</span>{multiline
      ? <textarea rows={4} value={resume[key]} placeholder={placeholder} onChange={e => update(key, e.target.value)} />
      : <input type={key === "email" ? "email" : "text"} value={resume[key]} placeholder={placeholder} onChange={e => update(key, e.target.value)} />}</label>
  );
  return <section className="page-container resume-workspace">
    <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line" /> ONE RESUME. MORE POSSIBILITIES.</div>
      <h1>{view === "resume" ? <>Your career, <span className="serif-accent">all together.</span></> : <>Meet your <span className="serif-accent">application copilot.</span></>}</h1>
      <p className="page-subtitle">{view === "resume" ? "For B.Tech students and freshers. Let your projects and skills tell your story." : "Internships and first jobs matched to your B.Tech study stage and skills."}</p></div>
      <div className="resume-export-actions"><button className="profile-shortcut" disabled={busy} onClick={exportResume}><Download size={17} /> Text</button><button className="profile-shortcut" disabled={busy} onClick={() => exportLatex("tex")}><Download size={17} /> LaTeX source</button><button className="profile-shortcut" disabled={busy} onClick={() => exportLatex("zip")}><Download size={17} /> Overleaf ZIP</button></div></div>
    {error && <div className="flash-message error-message" role="alert">{error}</div>}
    {notice && <div className="flash-message success-message" role="status">{notice}</div>}
    {view === "resume" ? <div className="resume-layout"><form className="profile-form" onSubmit={save}>
      <div className="form-section-heading"><span className="form-section-icon"><FileText size={18} /></span><div><h2>The essentials</h2><p>The details that introduce you.</p></div></div>
      <div className="form-grid">{textField("name", "Full name", "Your full name")}{textField("email", "Email", "you@example.com")}{textField("phone", "Phone", "+91 ...")}{textField("portfolio", "Portfolio / LinkedIn", "https://...")}{textField("summary", "Professional summary", "What do you bring to your next role?", true)}</div>
      <div className="form-section-heading form-section-spaced"><span className="form-section-icon"><FileText size={18} /></span><div><h2>Your B.Tech journey</h2><p>Third year: student roles and internships. Final semester: add graduate and fresher opportunities.</p></div></div>
      <div className="form-grid">
        <label className="form-field"><span>Degree</span><select value={resume.degree_program} onChange={e => update("degree_program", e.target.value)}><option>B.Tech</option><option>B.E.</option></select></label>
        <label className="form-field"><span>Current study stage</span><select value={resume.student_stage} onChange={e => update("student_stage", e.target.value)}><option value="third_year">3rd year / semesters 5–6</option><option value="final_semester">Final semester / completing degree</option><option value="fresher">Graduated fresher</option></select></label>
        {textField("college", "College / university", "Your institution")}{textField("branch", "Engineering branch", "CSE, IT, ECE, Mechanical...")}
        <label className="form-field"><span>Graduation year / batch</span><input type="number" min="2000" max="2100" placeholder="e.g. 2027" value={resume.graduation_year ?? ""} onChange={e => update("graduation_year", e.target.value ? Number(e.target.value) : null)} /></label>
        <label className="form-field"><span>CGPA <small>Optional · out of 10</small></span><input type="number" min="0" max="10" step="0.01" placeholder="e.g. 8.2" value={resume.cgpa ?? ""} onChange={e => update("cgpa", e.target.value ? Number(e.target.value) : null)} /></label>
      </div>
      <div className="form-section-heading form-section-spaced"><span className="form-section-icon"><Sparkles size={18} /></span><div><h2>Your experience & skills</h2><p>No full-time experience needed. Include internships, college clubs, hackathons, and coursework.</p></div></div>
      <div className="form-grid"><label className="form-field full-width"><span>Skills <small>Separate with commas</small></span><input value={resume.skills.join(",")} onChange={e => update("skills", e.target.value.split(","))} onBlur={() => update("skills", split(resume.skills.join(",")))} placeholder="React, JavaScript, Python, SQL" /></label>{textField("experience", "Experience", "Company · Role · Dates\nYour achievements and responsibilities", true)}{textField("education", "Education", "Degree · Institution · Graduation year", true)}{textField("certifications", "Certifications & achievements", "Courses, awards, publications...", true)}</div>
      <div className="project-heading"><div><h2>Projects</h2><p>Show what you have built.</p></div><button type="button" className="profile-shortcut" onClick={() => update("projects", [...resume.projects, { name: "", description: "", technologies: "", url: "" }])}><Plus size={16} /> Add project</button></div>
      {resume.projects.map((project, index) => <div className="project-editor" key={index}><div className="project-heading"><strong>Project {index + 1}</strong><button type="button" className="icon-button" aria-label={`Remove project ${index + 1}`} onClick={() => update("projects", resume.projects.filter((_, i) => i !== index))}><Trash2 size={16} /></button></div><div className="form-grid">{([['name', 'Project name'], ['technologies', 'Technologies'], ['description', 'Description & impact'], ['url', 'Project link']] as const).map(([key, label]) => <label className={`form-field ${key === "description" ? "full-width" : ""}`} key={key}><span>{label}</span><input value={project[key]} onChange={e => update("projects", resume.projects.map((p, i) => i === index ? { ...p, [key]: e.target.value } : p))} /></label>)}</div></div>)}
      <div className="form-section-heading form-section-spaced"><span className="form-section-icon"><ArrowRight size={18} /></span><div><h2>Your next chapter</h2><p>Set the rules for your application matches.</p></div></div>
      <div className="form-grid">{([['preferred_roles', 'Preferred roles', 'Frontend Developer, Software Engineering'], ['locations', 'Locations (blank = anywhere)', 'Bengaluru, Remote']] as const).map(([key, label, placeholder]) => <label className="form-field" key={key}><span>{label} <small>Comma separated</small></span><input value={resume[key].join(",")} placeholder={placeholder} onChange={e => update(key, e.target.value.split(","))} onBlur={() => update(key, split(resume[key].join(",")))} /></label>)}<label className="form-field"><span>Work mode</span><select value={resume.work_mode} onChange={e => update("work_mode", e.target.value)}>{["Any", "Remote", "Hybrid", "On-site"].map(m => <option key={m}>{m}</option>)}</select></label><label className="form-field"><span>Minimum match score: {resume.minimum_score}%</span><input type="range" min="1" max="100" value={resume.minimum_score} onChange={e => update("minimum_score", Number(e.target.value))} /></label></div>
      <div className="form-footer"><span>{dirty ? "You have unsaved changes" : "All changes saved"}</span><button className="primary-button" disabled={busy}>{busy ? "Saving..." : <><Check size={16} /> Save master resume</>}</button></div>
    </form><aside className="resume-aside"><span className="resume-stamp"><FileText size={26} /></span><h2>A foundation for every application.</h2><p>Your master resume holds the full picture. Each application includes a snapshot of this version, so you can see exactly what was shared.</p><div className="resume-checklist">{[["Contact details", !!resume.name && !!resume.email], ["Skills", resume.skills.some(s => s.trim())], ["Projects", resume.projects.length > 0], ["Role preferences", resume.preferred_roles.some(s => s.trim())]].map(([label, done]) => <div key={String(label)}><span className={done ? "step-done" : "step-open"}><Check size={13} /></span>{label}</div>)}</div><p>Export LaTeX source or an Overleaf ZIP from your current editor. In Overleaf, choose Upload Project, select the ZIP, set the compiler to XeLaTeX, and recompile. Uploading shares that resume with Overleaf. Review the PDF before use.</p><a href="https://docs.overleaf.com/managing-projects-and-files/uploading-a-project" target="_blank" rel="noreferrer">Overleaf upload instructions</a><small>Your master resume and the legacy student profile are separate. Matching uses this master resume.</small></aside></div>
      : <><div className="tracker-summary"><div><span className="summary-number">{matches.filter(m => m.eligible).length}</span><span className="summary-label">Matching opportunities</span></div><div><span className="summary-number">{submissions.filter(s => s.status === "simulated").length}</span><span className="summary-label">Demo simulations</span></div><div><span className="summary-number">{submissions.filter(s => s.status === "submitted").length}</span><span className="summary-label">Confirmed submissions</span></div></div>
      <div className="autopilot-panel"><div><span className="eyebrow">YOU SET THE DIRECTION</span><h2>Ready when you are.</h2><p>Use your saved priority and personal model to select relevant resume facts for each matching job. Your full master resume stays local. Each tailored resume has text, LaTeX source and an Overleaf project ZIP.</p><small>Prepare mode sends nothing to a company. Live mode sends eligible prepared drafts and new matches through your own submission connector. It receives filtered LaTeX source and must handle employer-required PDF compilation and upload. Enable hourly automatic preparation or live submission in My workspace & AI. Track outcomes in My applications.</small></div><div className="autopilot-controls"><select aria-label="Application mode" value={mode} onChange={e => setMode(e.target.value)}><option value="prepare">Prepare tailored resumes</option><option value="demo">Demo mode</option><option value="live">Live connector</option></select><button className="primary-button" disabled={busy || dirty} onClick={run}><Sparkles size={16} /> {busy ? "Processing..." : "Run auto-apply"}</button></div></div>
      <div className="section-title"><h2>Your student & fresher matches</h2><span>Senior roles are excluded. Check branch, batch and country requirements before applying.</span></div>
      {!matches.length && <div className="empty-state"><FileText size={24} /><strong>No student opportunities in the current feed</strong><span>Your study stage stays enforced. Check Discover jobs later or import a verified internship listing.</span></div>}
      <div className="match-grid">{matches.map(m => <article className="match-card" key={m.job_id}><div className="match-card-top"><span className="company-monogram">{m.company[0]}</span><span className={`match-score ${m.eligible ? "qualified" : ""}`}>{m.score}% match</span></div><h3>{m.title}</h3><p>{m.company} · {m.location}</p><div className="detail-tags"><span>{m.student_fit.label}</span><span>{m.work_mode}</span><span>{m.is_fictional ? "Fictional listing" : "Live listing"}</span></div><p className="match-reasons">{m.reasons.join(" · ")}</p><strong className={m.eligible ? "eligible-text" : "muted-text"}>{m.eligible ? "Matches your application rules" : "Outside application rules"}</strong></article>)}</div>
      <div className="section-title"><h2>Application activity</h2><span>Every attempt has a record.</span></div>
      {!submissions.length && <div className="empty-state"><FileText size={24} /><strong>No applications yet</strong><span>Save your master resume and run auto-apply to get started.</span></div>}
      <div className="submission-list">{submissions.map(s => <article className="submission-row" key={s.id}><div><h3>{s.title}</h3><p>{s.company} · {new Date(s.created_at).toLocaleString()}</p><small>{s.message}</small></div><span className={`submission-status ${s.status}`}>{s.status.replace("_", " ")}</span><button className="profile-shortcut" onClick={() => download(`application-${s.id}.json`, JSON.stringify(s.payload, null, 2), "application/json")}><Download size={15} /> Payload</button></article>)}</div></>}
  </section>;
}
