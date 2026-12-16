import { useEffect, useRef, useState } from "react";
import { ArrowLeft, ArrowRight, BookOpen, Check, X } from "lucide-react";

const steps = [
  { title: "Run Campus Compass on your device", label: "Local setup", target: "settings", action: "Configure my AI connection",
    intro: "Keep the backend and frontend running. Connect your personal Codex/Claude Code agent or test a model connection to open your workspace. This guide is optional.",
    points: ["Keep the frontend and backend running. See LOCAL_SETUP.txt for installation commands, then open http://127.0.0.1:5173.", "Setup scans Desktop, Downloads and common model folders. If no GGUF chat model is found, follow a model download link, save it in Desktop/AI Models and scan again. Extract a trusted llama.cpp runner there too, then choose your files and Start selected model. Running Ollama and LM Studio servers are also detected.", "Click Test my model connection. A real JSON response unlocks the workspace. Recheck after changing models or restarting the backend. Skip guide closes these instructions without bypassing setup."] },
  { title: "Make this workspace yours", label: "Your workspace", target: "settings", action: "Open workspace settings",
    intro: "This is your personal local copy. Choose the opportunities and tools that fit your next step.",
    points: ["Choose startups, established companies, or both. This sets priority without hiding unknown employers.", "In Appearance & readability choose your page colours, reading size, spacing and accent. Changes apply immediately and are remembered in this browser. Your profile photo and initials colour are separate settings.", "Your resume and history stay in this installation. A remote model only receives content when you choose and use it."] },
  { title: "Build your complete master resume", label: "Master resume", target: "resume", action: "Open master resume",
    intro: "Save everything you might want to highlight once. Job-specific resumes use a selection of those facts.",
    points: ["Add skills, projects, coursework, internships, education and achievements. Full-time experience is optional.", "Choose third year, final semester or graduated fresher so student screening follows your stage.", "Save preferred roles, locations and your minimum match score. Save changes before switching sections."] },
  { title: "Choose a model. Change it whenever you need.", label: "Your model", target: "settings", action: "Open model settings",
    intro: "Use your personal Codex/Claude Code session through the local plugin, or test a downloaded GGUF, Ollama, LM Studio or cloud API. The agent supplies its own intelligence and preserves validated facts.",
    points: ["For a downloaded GGUF, stop the model started by this app before starting a different one. Only detected chat-model candidates are offered; embeddings are excluded. A candidate still needs a successful test.", "To switch, open My workspace & AI, select your model or change the model name and server address, test it, then save. Cloud APIs require your own key under advanced connection settings.", "Testing pauses automatic processing. Re-enable it and save when ready. Existing application snapshots keep their prepared facts; regenerate an unsent draft to use the new model."] },
  { title: "Discover openings that fit your stage", label: "Discover jobs", target: "discover", action: "Open Discover jobs",
    intro: "Search monitored sources and use opportunity, employer, location and workplace filters.",
    points: ["Listings include source links and a student-role explanation. Verify country, degree, batch and full requirements on the source page.", "You can classify an employer as a startup or established company. Unknown employers remain visible.", "Sources refresh periodically, and open Discover updates every minute. The bell shows suitable newly discovered openings; desktop alerts are optional."] },
  { title: "Prepare first. Submit with evidence.", label: "Tailored resumes", target: "autopilot", action: "Open application copilot",
    intro: "The app selects existing resume facts for each job and keeps your full master unchanged.",
    points: ["Prepare mode saves a filtered resume and inclusion audit. It sends no application to a company.", "Download and review the tailored resume in My applications. Regenerate an unsent draft after changing your model or master resume.", "Live mode needs your own working company connector. Your external agent can instead apply using its own authorised tools and report the actual receipt. Demo is fictional and sends nothing."] },
  { title: "Keep track of what happens next", label: "Applications", target: "applications", action: "Open My applications",
    intro: "Keep drafts, confirmed or agent-reported applications, and employer outcomes distinct.",
    points: ["My applications shows prepared resumes, under review, interviews, offers, rejections and withdrawals.", "Update outcomes yourself, through your authorised agent, or through a configured status connector. Silence from an employer is not rejection.", "You can skip or close this guide at any time. Reopen it from Quick guide in the sidebar whenever you want a refresher."] },
] as const;

export type GuideTarget = typeof steps[number]["target"];

export default function UserGuide({ onDismiss, onNavigate }: {
  onDismiss: (status: "skipped" | "completed") => void;
  onNavigate: (target: GuideTarget) => void;
}) {
  const [index, setIndex] = useState(0);
  const dialog = useRef<HTMLDialogElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const step = steps[index];
  useEffect(() => {
    const element = dialog.current;
    if (element && !element.open) element.showModal();
    heading.current?.focus();
    return () => { if (element?.open) element.close(); };
  }, []);
  useEffect(() => { heading.current?.focus(); }, [index]);
  return <dialog ref={dialog} className="user-guide" aria-labelledby="guide-heading" onCancel={event => { event.preventDefault(); onDismiss("skipped"); }}>
    <div className="guide-top"><span><BookOpen size={17} /> YOUR OPTIONAL QUICK GUIDE</span><button className="text-button" onClick={() => onDismiss("skipped")}>Skip guide <X size={14} /></button></div>
    <nav className="guide-progress" aria-label="Guide steps">{steps.map((item, position) => <button key={item.label} aria-label={`Step ${position + 1}: ${item.label}`} aria-current={position === index ? "step" : undefined} className={position <= index ? "reached" : ""} onClick={() => setIndex(position)} />)}</nav>
    <p className="guide-step-count">STEP {index + 1} OF {steps.length}</p>
    <h2 id="guide-heading" ref={heading} tabIndex={-1}>{step.title}</h2>
    <p className="guide-intro">{step.intro}</p>
    <ul className="guide-points">{step.points.map(point => <li key={point}><span><Check size={13} /></span>{point}</li>)}</ul>
    <button className="guide-action" onClick={() => { onDismiss(index === steps.length - 1 ? "completed" : "skipped"); onNavigate(step.target); }}>{step.action} <ArrowRight size={15} /></button>
    <div className="guide-footer"><button className="text-button" disabled={index === 0} onClick={() => setIndex(value => value - 1)}><ArrowLeft size={14} /> Back</button><span>Explore at your own pace.</span>{index === steps.length - 1 ? <button className="primary-button" onClick={() => onDismiss("completed")}>Finish guide <Check size={15} /></button> : <button className="primary-button" onClick={() => setIndex(value => value + 1)}>Next <ArrowRight size={15} /></button>}</div>
  </dialog>;
}
