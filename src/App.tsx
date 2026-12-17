import ApplicationsDashboard from "./ApplicationsDashboard";
import JobImport from "./JobImport";
import WorkspaceSettings, { Avatar } from "./WorkspaceSettings";
import Notifications from "./Notifications";
import UserGuide, { type GuideTarget } from "./UserGuide";
import ResumeWorkspace from "./ResumeWorkspace";
import { useEffect, useMemo, useState } from "react";
import {
  ArrowDownRight,
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  Bookmark,
  BookOpen,
  BriefcaseBusiness,
  Check,
  ChevronDown,
  CircleHelp,
  Clock3,
  ExternalLink,
  Filter,
  GraduationCap,
  MapPin,
  Search,
  SlidersHorizontal,
  Sparkles,
  UserRound,
  X,
} from "lucide-react";
import {
  api,
  request,
  type ApplicationStatus,
  type Job,
  type ProfileInput,
  type StudentProfile,
  type TrackedJob,
  type FeedStatus,
  type Workspace,
} from "./api";

type Page = "discover" | "tracker" | "profile" | "resume" | "autopilot" | "settings" | "applications";
type ProfileDraft = {
  degree: string;
  field_of_study: string;
  graduation_year: string;
  skills: string;
  experience: string;
  preferred_roles: string;
  locations: string;
  remote_preference: ProfileInput["remote_preference"];
  weekly_availability_hours: string;
  work_authorization: string;
};

const statuses: ApplicationStatus[] = [
  "saved",
  "applied",
  "interview",
  "offer",
  "rejected",
  "withdrawn",
];

const emptyDraft: ProfileDraft = {
  degree: "",
  field_of_study: "",
  graduation_year: "",
  skills: "",
  experience: "",
  preferred_roles: "",
  locations: "",
  remote_preference: "any",
  weekly_availability_hours: "",
  work_authorization: "",
};

const statusLabel: Record<ApplicationStatus, string> = {
  saved: "Saved",
  applied: "Applied",
  interview: "Interview",
  offer: "Offer",
  rejected: "Rejected",
  withdrawn: "Withdrawn",
};

function toDraft(profile: StudentProfile): ProfileDraft {
  return {
    degree: profile.degree,
    field_of_study: profile.field_of_study,
    graduation_year: profile.graduation_year?.toString() ?? "",
    skills: profile.skills.join(", "),
    experience: profile.experience,
    preferred_roles: profile.preferred_roles.join(", "),
    locations: profile.locations.join(", "),
    remote_preference: profile.remote_preference,
    weekly_availability_hours: profile.weekly_availability_hours?.toString() ?? "",
    work_authorization: profile.work_authorization ?? "",
  };
}

function parseList(value: string): string[] {
  return value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

function toProfileInput(draft: ProfileDraft): ProfileInput {
  return {
    degree: draft.degree.trim(),
    field_of_study: draft.field_of_study.trim(),
    graduation_year: draft.graduation_year ? Number(draft.graduation_year) : null,
    skills: parseList(draft.skills),
    experience: draft.experience.trim(),
    preferred_roles: parseList(draft.preferred_roles),
    locations: parseList(draft.locations),
    remote_preference: draft.remote_preference,
    weekly_availability_hours: draft.weekly_availability_hours
      ? Number(draft.weekly_availability_hours)
      : null,
    work_authorization: draft.work_authorization.trim() || null,
  };
}

function formatDate(date: string | null): string {
  if (!date) return "Not specified";
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(new Date(date));
}

export default function App() {
  const [page, setPage] = useState<Page>("resume");
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [guideOpen, setGuideOpen] = useState(false);
  const [tailoringBusy, setTailoringBusy] = useState(false);
  const [profile, setProfile] = useState<StudentProfile | null>(null);
  const [draft, setDraft] = useState<ProfileDraft>(emptyDraft);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [applications, setApplications] = useState<TrackedJob[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<number | null>(null);
  const [query, setQuery] = useState("");
  const [location, setLocation] = useState("");
  const [workMode, setWorkMode] = useState("");
  const [employmentType, setEmploymentType] = useState("");
  const [studentStage, setStudentStage] = useState("");
  const [opportunity, setOpportunity] = useState("all");
  const [jobSource, setJobSource] = useState("");
  const [trackerFilter, setTrackerFilter] = useState<ApplicationStatus | "all">("all");
  const [loading, setLoading] = useState(true);
  const [savingProfile, setSavingProfile] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [feedStatus, setFeedStatus] = useState<FeedStatus | null>(null);
  const [refreshingFeeds, setRefreshingFeeds] = useState(false);

  useEffect(() => {
    if (workspace && workspace.guide_status === "new") setGuideOpen(true);
  }, [workspace?.guide_status]);

  async function dismissGuide(status: "skipped" | "completed") {
    setGuideOpen(false);
    if (!workspace) return;
    const nextStatus = workspace.guide_status === "completed" && status === "skipped" ? "completed" : status;
    setWorkspace(current => current ? { ...current, guide_status: nextStatus } : current);
    try {
      const saved = await api.saveGuideProgress(nextStatus);
      // Merge guide state only, so a concurrent preferences save stays intact.
      setWorkspace(current => current ? { ...current, guide_status: saved.guide_status } : current);
    } catch { setError("The guide is closed, but its progress could not be saved. You can reopen it from Quick guide."); }
  }

  function navigateFromGuide(target: GuideTarget) { setPage(target); }

  useEffect(() => {
    if (!loading && workspace?.ai_ready) api.getFeedStatus().then(setFeedStatus).catch(() => {});
  }, [loading, workspace?.ai_ready]);

  async function refreshLiveJobs() {
    setRefreshingFeeds(true);
    setError("");
    try {
      setFeedStatus(await api.refreshFeeds());
      const nextJobs = await api.getJobs({ q: query, location, workMode, type: employmentType, stage: studentStage, opportunity, source: jobSource });
      setJobs(nextJobs);
      setSelectedJobId(nextJobs[0]?.id ?? null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not refresh listings.");
    } finally {
      setRefreshingFeeds(false);
    }
  }

  const selectedJob = jobs.find((job) => job.id === selectedJobId) ?? null;
  const trackedByJob = useMemo(
    () => new Map(applications.map((item) => [item.job.id, item])),
    [applications],
  );
  const visibleApplications =
    trackerFilter === "all"
      ? applications
      : applications.filter((item) => item.application.status === trackerFilter);

  async function refreshApplications() {
    setApplications(await api.getApplications());
  }

  useEffect(() => {
    let active = true;
    api.getWorkspace()
      .then(async nextWorkspace => {
        // Recheck an existing configured connection at browser startup; this sends only a tiny test prompt.
        if (nextWorkspace.ai_provider === "compatible" && nextWorkspace.ai_model) {
          try {
            await request("/api/workspace/ai-test", { method: "POST" });
            nextWorkspace = await api.getWorkspace();
          } catch { nextWorkspace = { ...nextWorkspace, ai_ready: false }; }
        }
        if (active) setWorkspace(nextWorkspace);
      })
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : "Could not load the app.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!workspace?.onboarded || !workspace.ai_ready) return;
    let active = true;
    Promise.all([api.getProfile(), api.getJobs({ q: "", location: "", workMode: "", type: "" }), api.getApplications()])
      .then(([nextProfile, nextJobs, nextApplications]) => {
        if (!active) return;
        setProfile(nextProfile); setDraft(toDraft(nextProfile)); setJobs(nextJobs);
        setApplications(nextApplications); setSelectedJobId(nextJobs[0]?.id ?? null);
      }).catch(reason => { if (active) setError(reason instanceof Error ? reason.message : "Could not load the workspace."); });
    return () => { active = false; };
  }, [workspace?.onboarded, workspace?.ai_ready]);

  useEffect(() => {
    const requireSetup = () => setWorkspace(current => current ? { ...current, ai_ready: false } : current);
    window.addEventListener("ai-setup-required", requireSetup);
    const timer = window.setInterval(() => {
      api.getWorkspace().then(saved => setWorkspace(current => current ? { ...current, ai_ready: saved.ai_ready } : current)).catch(() => {});
    }, 60000);
    return () => { window.removeEventListener("ai-setup-required", requireSetup); window.clearInterval(timer); };
  }, []);

  useEffect(() => {
    if (page !== "discover" || loading || !workspace?.ai_ready || !workspace.onboarded) return;
    let active = true;
    async function updateDiscovery() {
      try {
        const [nextJobs, status] = await Promise.all([
          api.getJobs({ q: query, location, workMode, type: employmentType, stage: studentStage, opportunity, source: jobSource }),
          api.getFeedStatus(),
        ]);
        if (!active) return;
        setJobs(nextJobs); setFeedStatus(status);
        setSelectedJobId(current => nextJobs.some(job => job.id === current) ? current : nextJobs[0]?.id ?? null);
      } catch (reason) {
        if (active) setError(reason instanceof Error ? reason.message : "Could not update listings.");
      }
    }
    const timer = window.setTimeout(updateDiscovery, 220);
    const interval = window.setInterval(updateDiscovery, 60000);
    return () => { active = false; window.clearTimeout(timer); window.clearInterval(interval); };
  }, [page, loading, query, location, workMode, employmentType, studentStage, opportunity, jobSource, workspace]);

  async function openNotifiedJob(jobId: number) {
    setQuery(""); setLocation(""); setWorkMode(""); setEmploymentType("");
    setStudentStage(""); setOpportunity("all"); setJobSource("");
    setSelectedJobId(jobId); setPage("discover");
    try {
      const freshJobs = await api.getJobs({ q: "", location: "", workMode: "", type: "" });
      setJobs(freshJobs);
      setSelectedJobId(freshJobs.some(job => job.id === jobId) ? jobId : freshJobs[0]?.id ?? null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load this opening.");
    }
  }

  async function handleProfileSave(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setNotice("");
    setSavingProfile(true);
    try {
      const saved = await api.saveProfile(toProfileInput(draft));
      setProfile(saved);
      setDraft(toDraft(saved));
      setNotice("Your profile has been saved.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not save your profile.");
    } finally {
      setSavingProfile(false);
    }
  }

  async function handleSaveJob(job: Job) {
    setError("");
    setNotice("");
    try {
      await api.saveJob(job.id);
      await refreshApplications();
      setNotice(`${job.title} added to your tracker.`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not save this job.");
    }
  }

  async function handleApplicationChange(
    item: TrackedJob,
    status: ApplicationStatus,
    notes = item.application.notes,
  ) {
    setError("");
    try {
      await api.updateApplication(item.application.id, status, notes);
      await refreshApplications();
      setNotice(`${item.job.title} updated to ${statusLabel[status].toLowerCase()}.`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not update this application.");
    }
  }

  async function handleRemove(item: TrackedJob) {
    setError("");
    try {
      await api.deleteApplication(item.application.id);
      await refreshApplications();
      setNotice(`${item.job.title} removed from your tracker.`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not remove this job.");
    }
  }

  function updateDraft<K extends keyof ProfileDraft>(field: K, value: ProfileDraft[K]) {
    setDraft((current) => ({ ...current, [field]: value }));
  }

  async function prepareJob(job: Job) {
    setTailoringBusy(true); setError("");
    try {
      await request("/api/autopilot/run", { method: "POST", body: JSON.stringify({ mode: "prepare", job_id: job.id }) });
      setPage("applications");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not prepare this application."); }
    finally { setTailoringBusy(false); }
  }

  async function classifyCompany(job: Job, value: "startup" | "established" | "unknown") {
    if (!workspace) return;
    try {
      const saved = await api.saveWorkspace({ ...workspace, company_overrides: { ...workspace.company_overrides, [job.company]: value } });
      setWorkspace(saved); setNotice(`${job.company} classification saved. Your priority ranking will update.`);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not classify this company."); }
  }


  if (loading) {
    return (
      <div className="loading-screen">
        <span className="loading-mark"><Sparkles size={20} /></span>
        <p>Getting your workspace ready…</p>
      </div>
    );
  }

  if (!workspace) return <div className="loading-screen"><h1>Start the local backend</h1><p role="alert">{error || "The workspace could not be loaded."}</p><p>Keep the backend running on 127.0.0.1:8000. See LOCAL_SETUP.txt for commands.</p><button className="primary-button" onClick={() => window.location.reload()}>Retry connection</button></div>;

  if (workspace && (!workspace.onboarded || !workspace.ai_ready)) return <>
    {guideOpen && <UserGuide onDismiss={dismissGuide} onNavigate={() => {}} />}
    <WorkspaceSettings workspace={workspace} onSaved={setWorkspace} onboarding />
  </>;

  return (
    <div className="app-shell">
      {guideOpen && <UserGuide onDismiss={dismissGuide} onNavigate={navigateFromGuide} />}
      <aside className="sidebar">
        <a className="brand" href="#" onClick={() => setPage("discover")}>
          <span className="brand-mark"><ArrowUpRight size={20} strokeWidth={2.5} /></span>
          <span>campus<span className="brand-light">compass</span></span>
        </a>

        <div className="workspace-label">WORKSPACE</div>
        <nav className="main-nav" aria-label="Main navigation">
          <button className={page === "applications" ? "nav-link active" : "nav-link"} onClick={() => setPage("applications")}><BriefcaseBusiness size={17} /><span>My applications</span></button>
          <button className={page === "resume" ? "nav-link active" : "nav-link"} onClick={() => setPage("resume")}><UserRound size={17} /><span>Master resume</span></button>
          <button className={page === "autopilot" ? "nav-link active" : "nav-link"} onClick={() => setPage("autopilot")}><Sparkles size={17} /><span>Application copilot</span></button>
          <button className={page === "discover" ? "nav-link active" : "nav-link"} onClick={() => setPage("discover")}>
            <Search size={17} /> <span>Discover jobs</span>
          </button>
          <button className={page === "tracker" ? "nav-link active" : "nav-link"} onClick={() => setPage("tracker")}>
            <Bookmark size={17} /> <span>My tracker</span>
            <span className="nav-count">{applications.length}</span>
          </button>
          <button className={page === "profile" ? "nav-link active" : "nav-link"} onClick={() => setPage("profile")}>
            <GraduationCap size={17} /> <span>Student profile</span>
          </button>
          <button className={page === "settings" ? "nav-link active" : "nav-link"} onClick={() => setPage("settings")}><UserRound size={17} /><span>My workspace & AI</span></button>
          <button className="nav-link" onClick={() => setGuideOpen(true)}><BookOpen size={17} /><span>Quick guide</span></button>
        </nav>

        <div className="sidebar-bottom">
          <div className="privacy-card">
            <span className="privacy-icon"><CircleHelp size={16} /></span>
            <div>
              <strong>Just for you</strong>
              <p>Stored in your local database.</p>
            </div>
          </div>
          <div className="student-chip">
            <button className="avatar-button" aria-label="Edit your profile photo" onClick={() => setPage("settings")}><Avatar workspace={workspace} /></button>
            <span className="student-name">
              <strong>{workspace?.display_name || profile?.field_of_study || "Your workspace"}</strong>
              <small>{profile?.graduation_year ? `Class of ${profile.graduation_year}` : "Add your details"}</small>
            </span>
            <ChevronDown size={15} />
          </div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div className="breadcrumbs"><span>Workspace</span><span className="crumb-divider">/</span><strong>{page === "settings" ? "My workspace & AI" : page === "applications" ? "My applications" : page === "resume" ? "Master resume" : page === "autopilot" ? "Application copilot" : page === "discover" ? "Discover jobs" : page === "tracker" ? "My tracker" : "Student profile"}</strong></div>
          <div className="topbar-right">
            <span className="local-badge"><span className="live-dot" /> Local workspace</span>
            <Notifications onOpenJob={openNotifiedJob} /><button className="avatar-button" aria-label="Edit personal workspace" onClick={() => setPage("settings")}><Avatar workspace={workspace} className="top-avatar" /></button>
          </div>
        </header>

        {(error || notice) && (
          <div className={error ? "flash-message error-message" : "flash-message success-message"} role="status">
            <span>{error || notice}</span>
            <button aria-label="Dismiss message" onClick={() => { setError(""); setNotice(""); }}><X size={16} /></button>
          </div>
        )}

        {page === "settings" && workspace && <WorkspaceSettings workspace={workspace} onSaved={setWorkspace} />}
        {page === "applications" && <ApplicationsDashboard />}
        {(page === "resume" || page === "autopilot") && <ResumeWorkspace view={page} />}

        {page === "discover" && (
          <section className="page-container">
            <div className="page-heading">
              <div>
                <div className="eyebrow"><span className="eyebrow-line" /> FOR B.TECH STUDENTS & FRESHERS</div>
                <h1>Your first role <span className="serif-accent">starts here.</span></h1>
                <p className="page-subtitle">A little closer to the opportunity you’ve been working toward.</p>
              </div>
              <button className="profile-shortcut" onClick={() => setPage("profile")}>
                <span className="shortcut-icon"><GraduationCap size={19} /></span>
                <span><strong>{profile?.graduation_year ? `Class of ${profile.graduation_year}` : "Set up your profile"}</strong><small>{profile?.field_of_study || "Add your study details"}</small></span>
                <ArrowRight size={16} />
              </button>
            </div>

            <div className="sample-notice">
              <Sparkles size={16} />
              <span><strong>Student job watch:</strong> Y Combinator, Remote OK, Internshala, Deloitte, EY, KPMG, PwC, <a href="https://remotive.com" target="_blank" rel="noreferrer">Remotive</a> and <a href="https://www.arbeitnow.com" target="_blank" rel="noreferrer">Arbeitnow</a>. Availability and source health appear below.</span>
              <button className="text-button" disabled={refreshingFeeds} onClick={refreshLiveJobs}>{refreshingFeeds ? "Checking..." : "Check for updates"}</button>
            </div>
            <div className="feed-status" aria-live="polite">{feedStatus?.sources.map(source => <span key={source.name} className={source.error ? "feed-warning" : ""}><a href={source.url} target="_blank" rel="noreferrer"><strong>{source.name}</strong></a>: {source.last_success ? `Fetched ${new Date(source.last_success).toLocaleString()}` : "Not yet fetched"}{source.error ? ` — ${source.error}` : ""}</span>)}<small>Listings can close at any time. Remotive's public feed is delayed; verify availability and location restrictions on the source page. YC checks up to 12 public job descriptions per refresh; coverage is partial. Career sources are checked hourly; Remotive and Arbeitnow every six hours. Discover updates every minute while open.</small></div>

            <JobImport onImported={() => { void refreshLiveJobs(); }} />
            <div className="student-filter-panel">
              <div><GraduationCap size={23} /><span><strong>Built for your first step</strong><small>Technical roles only. Senior and leadership positions are hidden.</small></span></div>
              <label className="form-field"><span>Study stage</span><select value={studentStage} onChange={e => setStudentStage(e.target.value)}><option value="">Use saved master resume stage</option><option value="third_year">3rd year ? internships / student roles</option><option value="final_semester">Final semester ? internships & first jobs</option><option value="fresher">Graduated fresher ? first jobs</option></select></label>
              <label className="form-field"><span>Source / employer</span><select value={jobSource} onChange={e => setJobSource(e.target.value)}><option value="">All monitored sources</option><option value="Internshala">Internshala</option><option value="big4">Big Four companies</option>{["Y Combinator", "Remote OK", "Deloitte", "EY", "KPMG", "PwC", "Remotive", "Arbeitnow", "LinkedIn", "Indeed", "Wellfound", "Naukri", "Imported listing"].map(source => <option key={source}>{source}</option>)}</select></label>
              <label className="form-field"><span>Opportunity</span><select value={opportunity} onChange={e => setOpportunity(e.target.value)}><option value="all">All student & fresher roles</option><option value="internship">Internships & working student</option><option value="graduate">Graduate roles</option><option value="fresher">Fresher / junior roles</option></select></label>
            </div>
            <div className="search-panel">
              <label className="search-box">
                <Search size={18} />
                <input aria-label="Search jobs" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Role, company, or keyword" />
              </label>
              <label className="filter-box">
                <MapPin size={16} />
                <input aria-label="Filter by location" value={location} onChange={(event) => setLocation(event.target.value)} placeholder="Any location" />
              </label>
              <label className="select-box">
                <SlidersHorizontal size={16} />
                <select aria-label="Filter by work mode" value={workMode} onChange={(event) => setWorkMode(event.target.value)}>
                  <option value="">Any workplace</option>
                  <option>Remote</option>
                  <option>Hybrid</option>
                  <option>On-site</option>
                  <option>Not specified</option>
                </select>
              </label>
              <button className="filter-button" onClick={() => { setQuery(""); setLocation(""); setWorkMode(""); setEmploymentType(""); setJobSource(""); setOpportunity("all"); }}><Filter size={16} /> Clear</button>
            </div>

            <div className="results-toolbar">
              <div>
                <span className="result-count">{jobs.length}</span>
                <span className="result-label">{jobs.length === 1 ? "opportunity" : "opportunities"}</span>
                {query || location || workMode || employmentType ? <span className="filtered-label">matching your filters</span> : <span className="filtered-label">to explore</span>}
              </div>
              <label className="sort-control">
                <span>Type</span>
                <select aria-label="Filter by employment type" value={employmentType} onChange={(event) => setEmploymentType(event.target.value)}>
                  <option value="">All types</option>
                  <option>Internship</option>
                  <option>Co-op</option>
                  <option>Full-time</option>
                  <option>Part-time</option>
                  <option>Contract</option>
                  <option>Freelance</option>
                  <option>Not specified</option>
                </select>
              </label>
            </div>

            <div className="job-layout">
              <div className="job-list" aria-label="Job listings">
                {jobs.map((job) => {
                  const tracked = trackedByJob.has(job.id);
                  return (
                    <button key={job.id} className={selectedJobId === job.id ? "job-card selected" : "job-card"} onClick={() => setSelectedJobId(job.id)}>
                      <span className="company-monogram">{job.company.slice(0, 1)}</span>
                      <span className="job-card-body">
                        <span className="job-title-row"><strong>{job.title}</strong>{tracked && <span className="saved-mark"><Check size={12} /> Saved</span>}</span>
                        <span className="company-line">{job.company}</span><span className="student-role-badge">{job.student_fit.label} ? {job.company_type === "unknown" ? "Company type unclassified" : job.company_type === "startup" ? "Startup" : "Established company"}</span>
                        <span className="job-meta"><span><MapPin size={13} />{job.location}</span><i />{job.employment_type}<i />{job.work_mode}</span>
                        <span className="job-card-bottom"><span className="salary">{job.salary || "Salary not listed"}</span><span className="posted-time"><Clock3 size={12} /> {job.source}</span></span>
                      </span>
                    </button>
                  );
                })}
                {jobs.length === 0 && <div className="empty-state"><Search size={22} /><strong>No jobs found</strong><span>No matching student or fresher openings in the current feeds. Try another location or opportunity type; experienced roles remain excluded.</span></div>}
              </div>

              {selectedJob ? (
                <article className="job-detail">
                  <div className="detail-topline"><span className="fictional-tag">VIA {selectedJob.source.toUpperCase()}</span><button className="icon-button" aria-label="Close job details" onClick={() => setSelectedJobId(null)}><X size={18} /></button></div>
                  <div className="detail-heading">
                    <span className="company-monogram large">{selectedJob.company.slice(0, 1)}</span>
                    <div><h2>{selectedJob.title}</h2><p>{selectedJob.company}</p></div>
                  </div>
                  <div className="detail-tags"><span><MapPin size={14} />{selectedJob.location}</span><span><BriefcaseBusiness size={14} />{selectedJob.employment_type}</span><span>{selectedJob.work_mode}</span></div>
                  <div className="detail-salary">{selectedJob.salary || "Salary not listed"} <span>· Deadline {formatDate(selectedJob.deadline)}</span></div>
                  <div className="student-role-note"><strong>{selectedJob.student_fit.label}</strong><p>{selectedJob.student_fit.reason}</p><small>This is a listing-based suggestion. Check eligible degree branches, graduation batch, work authorization, and any local enrollment requirement.</small></div><div className="detail-divider" />
                  <h3>{selectedJob.description_scope ? "Listing summary" : "About this role"}</h3>
                  {selectedJob.description_scope && <p className="detail-disclaimer">{selectedJob.description_scope}</p>}
                  <p className="detail-description">{selectedJob.description.replace("[FICTIONAL SAMPLE — NOT A REAL OPENING] ", "")}</p>
                  <h3>Listing tags / skills</h3>
                  <ul className="requirements-list">{selectedJob.requirements.map((requirement) => <li key={requirement}><Check size={14} />{requirement}</li>)}</ul>
                  <div className="source-card"><span className="source-symbol"><ExternalLink size={15} /></span><span><strong>Original listing on {selectedJob.source}</strong><small>Fetched {formatDate(selectedJob.fetched_at)}</small></span><a href={selectedJob.original_url} target="_blank" rel="noreferrer" aria-label="Open original listing"><ArrowUpRight size={16} /></a></div>
                  <div className="company-classification"><label className="form-field"><span>Company type <small>Your classification controls priority</small></span><select aria-label="Company classification" value={selectedJob.company_type} onChange={event => classifyCompany(selectedJob, event.target.value as "startup" | "established" | "unknown")}><option value="unknown">Unknown - keep visible</option><option value="startup">Startup</option><option value="established">Established company</option></select></label></div>
                  <button className="primary-button prepare-job-button" disabled={tailoringBusy} onClick={() => prepareJob(selectedJob)}><Sparkles size={15} /> {tailoringBusy ? "Preparing your tailored resume..." : "Prepare job-specific resume"}</button>
                  <div className="detail-actions">
                    {trackedByJob.has(selectedJob.id) ? (
                      <button className="primary-button is-saved" disabled><Check size={16} /> In your tracker</button>
                    ) : (
                      <button className="primary-button" onClick={() => void handleSaveJob(selectedJob)}><Bookmark size={16} /> Save opportunity</button>
                    )}
                    <a className="apply-link" href={selectedJob.application_url} target="_blank" rel="noreferrer">View job & apply <ExternalLink size={14} /></a>
                  </div>
                  <p className="detail-disclaimer"><CircleHelp size={13} /> Confirm the full requirements and current availability on the source site. Opening a listing does not submit an application.</p>
                </article>
              ) : (
                <div className="job-detail detail-empty"><span className="empty-illustration"><ArrowDownRight size={26} /></span><strong>Choose an opportunity</strong><p>Select a listing to see role details and application links.</p></div>
              )}
            </div>
          </section>
        )}

        {page === "tracker" && (
          <section className="page-container secondary-page">
            <div className="page-heading compact-heading">
              <div><div className="eyebrow"><span className="eyebrow-line" /> KEEP YOUR MOMENTUM</div><h1>Your <span className="serif-accent">job journey.</span></h1><p className="page-subtitle">Everything you’re exploring, all in one place.</p></div>
              <button className="primary-button compact-button" onClick={() => setPage("discover")}><Search size={16} /> Find opportunities</button>
            </div>
            <div className="tracker-summary">
              <div><span className="summary-number">{applications.length}</span><span className="summary-label">Total tracked</span></div>
              <div><span className="summary-number">{applications.filter((item) => item.application.status === "applied").length}</span><span className="summary-label">Applications sent</span></div>
              <div><span className="summary-number">{applications.filter((item) => item.application.status === "interview").length}</span><span className="summary-label">In interview</span></div>
            </div>
            <div className="tracker-toolbar">
              <div><h2>Saved opportunities</h2><span>Move each opportunity along as you apply.</span></div>
              <label className="sort-control"><span>Status</span><select aria-label="Filter by application status" value={trackerFilter} onChange={(event) => setTrackerFilter(event.target.value as ApplicationStatus | "all")}><option value="all">All statuses</option>{statuses.map((status) => <option key={status} value={status}>{statusLabel[status]}</option>)}</select></label>
            </div>
            <div className="tracker-list">
              {visibleApplications.map((item) => (
                <article className="tracker-card" key={item.application.id}>
                  <span className="company-monogram">{item.job.company.slice(0, 1)}</span>
                  <div className="tracker-job"><strong>{item.job.title}</strong><span>{item.job.company} <i /> {item.job.location}</span><a href={item.job.application_url} target="_blank" rel="noreferrer">Application link <ExternalLink size={13} /></a></div>
                  <label className="status-select"><span>Status</span><select value={item.application.status} onChange={(event) => void handleApplicationChange(item, event.target.value as ApplicationStatus)}>{statuses.map((status) => <option key={status} value={status}>{statusLabel[status]}</option>)}</select></label>
                  <button className="remove-button" onClick={() => void handleRemove(item)} title="Remove from tracker" aria-label={`Remove ${item.job.title} from tracker`}><X size={16} /></button>
                </article>
              ))}
              {visibleApplications.length === 0 && <div className="empty-state tracker-empty"><Bookmark size={22} /><strong>{applications.length ? "Nothing in this status yet" : "Your tracker is ready"}</strong><span>{applications.length ? "Choose another status filter to see your jobs." : "Save an opportunity from Discover jobs to get started."}</span>{!applications.length && <button className="text-button" onClick={() => setPage("discover")}>Explore jobs <ArrowRight size={14} /></button>}</div>}
            </div>
          </section>
        )}

        {page === "profile" && (
          <section className="page-container secondary-page profile-page">
            <div className="page-heading compact-heading">
              <div><div className="eyebrow"><span className="eyebrow-line" /> YOUR STARTING POINT</div><h1>A profile that <span className="serif-accent">feels like you.</span></h1><p className="page-subtitle">Add what you’re comfortable sharing. You can change it any time.</p></div>
            </div>
            <div className="profile-note"><CircleHelp size={17} /><span>This profile is stored in your local development database. Work authorization is optional; leaving it blank means unknown.</span></div>
            <form className="profile-form" onSubmit={(event) => void handleProfileSave(event)}>
              <div className="form-section-heading"><span className="form-section-icon"><GraduationCap size={18} /></span><div><h2>Education</h2><p>Where you are in your studies.</p></div></div>
              <div className="form-grid">
                <label className="form-field"><span>Degree</span><input value={draft.degree} onChange={(event) => updateDraft("degree", event.target.value)} placeholder="e.g. Bachelor of Science" /></label>
                <label className="form-field"><span>Field of study</span><input value={draft.field_of_study} onChange={(event) => updateDraft("field_of_study", event.target.value)} placeholder="e.g. Computer Science" /></label>
                <label className="form-field"><span>Graduation year</span><input type="number" min="1900" max="2100" value={draft.graduation_year} onChange={(event) => updateDraft("graduation_year", event.target.value)} placeholder="e.g. 2027" /></label>
              </div>

              <div className="form-section-heading form-section-spaced"><span className="form-section-icon"><Sparkles size={17} /></span><div><h2>What you bring</h2><p>Skills and experience you’d like to highlight.</p></div></div>
              <div className="form-grid">
                <label className="form-field full-width"><span>Skills <small>Separate with commas</small></span><input value={draft.skills} onChange={(event) => updateDraft("skills", event.target.value)} placeholder="e.g. Python, research, communication" /></label>
                <label className="form-field full-width"><span>Experience</span><textarea rows={4} value={draft.experience} onChange={(event) => updateDraft("experience", event.target.value)} placeholder="Projects, part-time work, volunteering, or anything else you’d like to include…" /></label>
              </div>

              <div className="form-section-heading form-section-spaced"><span className="form-section-icon"><BriefcaseBusiness size={17} /></span><div><h2>What you’re looking for</h2><p>Your preferences help narrow down opportunities.</p></div></div>
              <div className="form-grid">
                <label className="form-field"><span>Preferred roles <small>Separate with commas</small></span><input value={draft.preferred_roles} onChange={(event) => updateDraft("preferred_roles", event.target.value)} placeholder="e.g. Data analyst, UX designer" /></label>
                <label className="form-field"><span>Locations <small>Separate with commas</small></span><input value={draft.locations} onChange={(event) => updateDraft("locations", event.target.value)} placeholder="e.g. Boston, Remote" /></label>
                <label className="form-field"><span>Remote preference</span><select value={draft.remote_preference} onChange={(event) => updateDraft("remote_preference", event.target.value as ProfileDraft["remote_preference"])}><option value="any">No preference</option><option value="remote">Remote</option><option value="hybrid">Hybrid</option><option value="on-site">On-site</option></select></label>
                <label className="form-field"><span>Weekly availability <small>Hours per week</small></span><input type="number" min="0" max="168" value={draft.weekly_availability_hours} onChange={(event) => updateDraft("weekly_availability_hours", event.target.value)} placeholder="e.g. 20" /></label>
                <label className="form-field full-width"><span>Work authorization <small>Optional; only share if you choose</small></span><textarea rows={2} value={draft.work_authorization} onChange={(event) => updateDraft("work_authorization", event.target.value)} placeholder="Leave blank if you prefer not to say or are unsure." /></label>
              </div>
              <div className="form-footer"><span>Unknown or blank answers are okay.</span><button className="primary-button" disabled={savingProfile}>{savingProfile ? "Saving…" : <><Check size={16} /> Save profile</>}</button></div>
            </form>
            <div className="profile-reminder"><ArrowLeft size={15} /><button onClick={() => setPage("discover")}>Back to job discovery</button><span>Next up: use your profile to explore better-matched roles.</span></div>
          </section>
        )}

        <footer className="page-footer"><span>Made for the next step, not the whole staircase.</span><span>Single-user development mode <i /> Student openings ? Live source monitoring</span></footer>
      </main>
    </div>
  );
}
