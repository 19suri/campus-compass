import { useEffect, useRef, useState } from "react";
import { ArrowLeft, ArrowRight, BookOpen, Check, X } from "lucide-react";

const steps = [
  { title: "Run Campus Compass on your device", label: "Local setup", target: "settings", action: "Configure my AI connection",
    intro: "Keep the backend and frontend terminals running while you use your private local workspace. This guide is optional; a verified AI connection is required.",
    points: ["Open http://127.0.0.1:5173 after starting the backend on 127.0.0.1:8000 and the frontend with npm run dev -- --host 127.0.0.1. See LOCAL_SETUP.txt in the project for installation commands.", "Start Ollama or LM Studio, download a text model, then detect and select it. Or choose OpenAI or Claude and enter your own API key and available model ID. Cloud models need internet and separately billed API access.", "Click Test my model connection. Only a successful JSON response unlocks the workspace. Recheck after changing models or keys or restarting the backend. Skip guide closes these instructions without bypassing setup."] },
  { title: "Make this workspace yours", label: "Your workspace", target: "settings", action: "Open workspace settings",
    intro: "This is your personal local copy. Choose the opportunities and tools that fit your next step.",
    points: ["Choose startups, established companies, or both. This sets priority without hiding unknown employers.", "Upload a profile photo or choose an initials colour in My workspace & AI.", "Your resume and history stay in this installation. A remote model only receives content when you choose and use it."] },
  { title: "Build your complete master resume", label: "Master resume", target: "resume", action: "Open master resume",
    intro: "Save everything you might want to highlight once. Job-specific resumes use a selection of those facts.",
    points: ["Add skills, projects, coursework, internships, education and achievements. Full-time experience is optional.", "Choose third year, final semester or graduated fresher so student screening follows your stage.", "Save preferred roles, locations and your minimum match score. Save changes before switching sections."] },
  { title: "Choose a model. Change it whenever you need.", label: "Your model", target: "settings", action: "Open model settings",
    intro: "Use your own local Ollama or LM Studio model, or a cloud API. Verify a working connection before using the workspace. Choosing keyword-only or external-agent mode returns you to required AI setup.",
    points: ["For Ollama, download your preferred model yourself, then refresh the installed-model list and use its exact name.", "To switch, open My workspace & AI, change Your model name (and base URL/key for a different provider), test it, then save.", "Testing pauses built-in automatic processing. Re-enable it and save only after you are ready. Existing application snapshots keep the version already prepared; regenerate an unsent draft to use the new model."] },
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
