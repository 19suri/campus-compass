import { useEffect, useState } from "react";
import { ArrowRight, Building2, Check, Cpu, ImagePlus, KeyRound, RefreshCw, Rocket, ShieldCheck, Sparkles, UserRound } from "lucide-react";
import { api, request, type Workspace } from "./api";
import LocalModelSetup from "./LocalModelSetup";
import AppearanceSettings from "./AppearanceSettings";
import PersonalAgentSetup from "./PersonalAgentSetup";

function isLocalOllama(value: string) {
  return /^https?:\/\/(?:localhost|127\.0\.0\.1|\[::1\]):11434(?:\/|$)/i.test(value);
}

type LocalService = { name: string; base_url: string; available: boolean; models: string[] };

export function Avatar({ workspace, className = "avatar" }: { workspace: Workspace | null; className?: string }) {
  return <span className={`${className} avatar-${workspace?.avatar_color || "forest"}`}>
    {workspace?.avatar ? <img src={workspace.avatar} alt="Your avatar" /> : workspace?.display_name ? workspace.display_name.split(/\s+/).map(word => word[0]).join("").slice(0, 2).toUpperCase() : <UserRound size={17} />}
  </span>;
}

export default function WorkspaceSettings({ workspace, onSaved, onboarding = false }: { workspace: Workspace; onSaved: (workspace: Workspace) => void; onboarding?: boolean }) {
  const [draft, setDraft] = useState<Workspace>(onboarding && workspace.ai_provider === "rules" ? { ...workspace, ai_provider: "compatible", automatic_enabled: false } : workspace);
  const [services, setServices] = useState<LocalService[]>([]);
  const [providerModels, setProviderModels] = useState<string[]>([]);
  const [listingModels, setListingModels] = useState(false);
  const [aiKey, setAiKey] = useState("");
  const [connectorToken, setConnectorToken] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const usingOllama = isLocalOllama(draft.ai_base_url);
  async function refreshModels() {
    try {
      const result = await request<{ services: LocalService[]; message: string }>("/api/workspace/ai-discovery");
      setServices(result.services);
    } catch { setError("Could not detect running models. Check the backend connection."); }
  }
  useEffect(() => { void refreshModels(); }, []);
  function chooseConnection(base: string, model = "") {
    setDraft(current => ({ ...current, ai_provider: "compatible", ai_base_url: base, ai_model: model, automatic_enabled: false }));
    setAiKey(""); setProviderModels([]); setMessage("");
  }
  async function syncConnection() {
    const saved = await api.getWorkspace();
    setDraft(current => ({ ...current, ai_provider: saved.ai_provider, ai_base_url: saved.ai_base_url, ai_model: saved.ai_model, automatic_enabled: false, ai_ready: saved.ai_ready }));
    onSaved(saved);
  }
  function update<K extends keyof Workspace>(key: K, value: Workspace[K]) { setDraft(current => ({ ...current, [key]: value })); setMessage(""); }
  async function upload(file?: File) {
    if (!file) return;
    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type) || file.size > 5 * 1024 * 1024) { setError("Choose a PNG, JPEG or WebP image under 5 MB."); return; }
    try {
      const bitmap = await createImageBitmap(file);
      const canvas = document.createElement("canvas"); canvas.width = 200; canvas.height = 200;
      const context = canvas.getContext("2d"); if (!context) throw new Error("Image processing unavailable.");
      const side = Math.min(bitmap.width, bitmap.height);
      context.drawImage(bitmap, (bitmap.width - side) / 2, (bitmap.height - side) / 2, side, side, 0, 0, 200, 200);
      bitmap.close(); update("avatar", canvas.toDataURL("image/jpeg", .85)); setError("");
    } catch { setError("Could not read this image. Try a different file."); }
  }
  async function save(event: React.FormEvent) {
    event.preventDefault(); setBusy(true); setError(""); setMessage("");
    try {
      if (onboarding && !workspace.ai_ready) throw new Error("Connect your personal agent or test your model before continuing.");
      if (draft.ai_provider === "compatible" || connectorToken) await request("/api/workspace/credentials", { method: "PUT", body: JSON.stringify({ ...(draft.ai_provider === "compatible" ? { ai_base_url: draft.ai_base_url, ai_key: aiKey || (draft.ai_base_url === workspace.ai_base_url ? undefined : "") } : {}), ...(connectorToken ? { connector_token: connectorToken } : {}) }) });
      const saved = await api.saveWorkspace({ ...draft, onboarded: true });
      setDraft(saved); setAiKey(""); setConnectorToken(""); onSaved(saved); setMessage("Your personal workspace is ready. Preferences and avatar saved.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not save settings."); }
    finally { setBusy(false); }
  }
  async function listProviderModels() {
    setBusy(true); setListingModels(true); setError(""); setMessage("");
    try {
      const result = await request<{ models: string[]; message: string }>("/api/workspace/ai-models", { method: "POST", body: JSON.stringify({ ai_base_url: draft.ai_base_url, ...(aiKey ? { ai_key: aiKey } : {}) }) });
      setProviderModels(result.models); setMessage(result.models.length ? result.message : "No models listed. Load or download a text model, then refresh; you can also enter its ID manually.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Model listing failed."); }
    finally { setBusy(false); setListingModels(false); }
  }
  async function testConnection() {
    setBusy(true); setError(""); setMessage("");
    try {
      if (draft.ai_provider === "compatible") await request("/api/workspace/credentials", { method: "PUT", body: JSON.stringify({ ai_base_url: draft.ai_base_url, ai_key: aiKey || (draft.ai_base_url === workspace.ai_base_url ? undefined : "") }) });
      const saved = await api.saveWorkspace({ ...draft, onboarded: workspace.onboarded, automatic_enabled: false });
      setDraft(saved); setAiKey("");
      try {
        await request("/api/workspace/ai-test", { method: "POST" });
      } catch (reason) { onSaved(await api.getWorkspace()); throw reason; }
      const verified = await api.getWorkspace();
      setDraft(verified); onSaved(verified); setMessage("Your own model connection is working. No resume or application was sent during this test.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Connection test failed."); }
    finally { setBusy(false); }
  }
  function agentChanged(saved: Workspace) { setDraft(current => ({ ...current, ai_provider: saved.ai_provider, ai_ready: saved.ai_ready, automatic_enabled: false })); onSaved(saved); }
  async function chooseAgent() {
    setBusy(true); setError("");
    try { agentChanged(await api.saveWorkspace({ ...draft, ai_provider: "external_agent", automatic_enabled: false })); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not select agent mode."); }
    finally { setBusy(false); }
  }
  const connectionMatches = draft.ai_provider === workspace.ai_provider && draft.ai_base_url === workspace.ai_base_url && draft.ai_model === workspace.ai_model && !aiKey;
  return <section className={onboarding ? "onboarding-shell" : "page-container settings-page"}>
    {onboarding && <div className="onboarding-brand"><span className="brand-mark"><ArrowRight size={20} /></span>campuscompass <span>PERSONAL EDITION</span></div>}
    <div className="page-heading"><div><div className="eyebrow"><ShieldCheck size={14} /> YOUR PERSONAL CAREER WORKSPACE</div><h1>{onboarding ? "Let’s get you started." : "Make yourself at home."}</h1><p className="page-subtitle">Connect your personal agent or model, then make your workspace comfortable.</p></div></div>
    <nav className="settings-jump-links" aria-label="Settings sections"><a href="#personal-agent">Personal agent</a><a href="#local-ai">Local AI</a><a href="#connection">Connection test</a><a href="#appearance">Appearance</a><a href="#personal-profile">Profile</a><a href="#automation">Automation</a></nav>
    <div className={`connection-banner ${workspace.ai_ready && connectionMatches ? "verified" : ""}`} role="status"><ShieldCheck size={22} /><div><strong>{workspace.ai_ready && connectionMatches ? (workspace.ai_provider === "external_agent" ? "Your personal agent is connected" : "Your AI connection is verified") : "Connect your AI to continue"}</strong><p>{workspace.ai_ready && connectionMatches ? (workspace.ai_provider === "external_agent" ? "Your personal agent is connected. Its own session supplies intelligence." : "Your selected model passed a real JSON response test.") : "Connect your personal agent, or test a local model/API connection below."}</p></div></div>
    {error && <div className="flash-message error-message" role="alert">{error}</div>}{message && <div className="flash-message success-message" role="status">{message}</div>}
    <form onSubmit={save} className="settings-form">
      <PersonalAgentSetup workspace={workspace} onChanged={agentChanged} selectAgent={chooseAgent} selectModel={() => chooseConnection(draft.ai_base_url, draft.ai_model)} busy={busy} />
      {draft.ai_provider !== "external_agent" && <>
      <section className="settings-card" id="local-ai"><LocalModelSetup services={services} refresh={refreshModels} choose={chooseConnection} changed={syncConnection} disabled={busy} /></section>
      <section className="settings-card" id="connection"><div className="settings-section-title"><Cpu size={22} /><div><span className="setup-badge">2 · VERIFY YOUR CONNECTION</span><h2>Give your model a quick check</h2><p>The test sends a small JSON prompt. It never sends your resume or an application.</p></div></div>
        <div className="connection-presets"><button className="profile-shortcut" type="button" disabled={busy} onClick={() => chooseConnection("http://127.0.0.1:8084/v1", "campus-local")}>Downloaded GGUF</button><button className="profile-shortcut" type="button" disabled={busy} onClick={() => chooseConnection("http://localhost:11434/v1")}>Ollama</button><button className="profile-shortcut" type="button" disabled={busy} onClick={() => chooseConnection("http://localhost:1234/v1")}>LM Studio</button></div>
        <div className="form-grid"><label className="form-field"><span>Model server address</span><input disabled={busy} required value={draft.ai_base_url} onChange={e => update("ai_base_url", e.target.value)} placeholder="http://127.0.0.1:8084/v1" /><small>Use the local address shown by your model runner.</small></label><label className="form-field"><span>Model name</span><input disabled={busy} required list="provider-model-list" value={draft.ai_model} onChange={e => update("ai_model", e.target.value)} placeholder="campus-local" /><small>{usingOllama ? "Enter the installed Ollama model name." : "Use campus-local for a model started by this app."}</small></label></div>
        <div className="connection-actions"><button className="profile-shortcut" type="button" disabled={busy} onClick={listProviderModels}><RefreshCw size={16} /> {listingModels ? "Listing…" : "List server models"}</button><button className="primary-button" type="button" disabled={busy || !draft.ai_model} onClick={testConnection}><KeyRound size={16} /> {busy ? "Please wait…" : "Test my model connection"}</button></div>
        {providerModels.length > 0 && <label className="form-field"><span>Models listed by this server</span><select disabled={busy} value={providerModels.includes(draft.ai_model) ? draft.ai_model : ""} onChange={e => update("ai_model", e.target.value)}><option value="">Choose a text/chat model</option>{providerModels.map(model => <option key={model} value={model}>{model}</option>)}</select></label>}
        <datalist id="provider-model-list">{providerModels.map(model => <option key={model} value={model} />)}</datalist>
        <details className="advanced-connection"><summary>Cloud APIs, authentication & other local servers</summary><p>Cloud APIs need internet and your own separately billed API key. Work content goes to the provider you choose. Local servers can also require a token.</p><div className="connection-presets"><button className="profile-shortcut" type="button" disabled={busy} onClick={() => chooseConnection("https://api.openai.com/v1")}>OpenAI API</button><button className="profile-shortcut" type="button" disabled={busy} onClick={() => chooseConnection("https://api.anthropic.com/v1")}>Claude API</button></div><label className="form-field"><span>Personal API key or local server token</span><input disabled={busy} type="password" autoComplete="off" value={aiKey} onChange={e => setAiKey(e.target.value)} placeholder="Leave blank for local AI without authentication" /><small>{draft.ai_key_present ? "A key is available for the saved connection. " : ""}Keys stay in server memory until restart. Never use a chat website password.</small></label><p>Custom loopback ports are supported in the server address field. For Ollama, install a text model and run its server. For LM Studio, load the model and start its local server. See LOCAL_SETUP.txt for details.</p></details>
        <p className="settings-footnote">Testing saves the connection and pauses automatic processing. Readiness expires after an hour or a backend restart. Every tailoring request still validates the selected resume facts.</p>
      </section>
      </>}
      <AppearanceSettings />
      <section className="settings-card" id="personal-profile"><div className="settings-section-title"><UserRound size={22} /><div><h2>Your personal profile</h2><p>Stored in your local workspace.</p></div></div><div className="identity-editor"><Avatar workspace={draft} className="profile-avatar" /><div><label className="upload-avatar"><ImagePlus size={16} /> Change photo<input type="file" accept="image/png,image/jpeg,image/webp" onChange={e => upload(e.target.files?.[0])} /></label>{draft.avatar && <button className="text-button" type="button" onClick={() => update("avatar", "")}>Use initials</button>}</div></div><div className="form-grid"><label className="form-field"><span>Your name</span><input required maxLength={100} value={draft.display_name} onChange={e => update("display_name", e.target.value)} placeholder="What should we call you?" /></label><label className="form-field"><span>Avatar colour</span><select value={draft.avatar_color} onChange={e => update("avatar_color", e.target.value as Workspace["avatar_color"])}>{["forest", "indigo", "amber", "rose"].map(colour => <option key={colour}>{colour}</option>)}</select></label></div>
        <label className="form-field"><span>Your career goals</span><textarea maxLength={2000} rows={3} value={draft.career_goals || ""} onChange={e => update("career_goals", e.target.value)} placeholder="Roles, interests, priorities and constraints you want your personal agent to consider" /></label>
        <h3>Which opportunities come first?</h3><div className="preference-cards">{([{ value: "startups", title: "Startups", text: "Small teams and broad ownership.", icon: Rocket }, { value: "established", title: "Established companies", text: "Structured teams and graduate programmes.", icon: Building2 }, { value: "both", title: "Open to both", text: "Start with the opportunity that fits.", icon: Sparkles }] as const).map(choice => <button className={`preference-card ${draft.company_priority === choice.value ? "selected" : ""}`} key={choice.value} type="button" aria-pressed={draft.company_priority === choice.value} onClick={() => update("company_priority", choice.value)}><choice.icon size={22} /><strong>{choice.title}</strong><span>{choice.text}</span>{draft.company_priority === choice.value && <Check size={16} />}</button>)}</div>
      </section>
      <section className="settings-card" id="automation"><div className="settings-section-title"><ShieldCheck size={22} /><div><h2>Application automation</h2><p>Choose what happens after you have verified your AI and saved your resume.</p></div></div><label className="form-field toggle-field"><input type="checkbox" checked={draft.automatic_enabled} disabled={!workspace.ai_ready || !connectionMatches || draft.ai_provider !== "compatible"} onChange={e => update("automatic_enabled", e.target.checked)} /><span>Process matching jobs in the background<small>Hourly while the backend runs. Enable this after testing your connection.</small></span></label><details><summary>Automatic action & submission connector</summary><div className="form-grid"><label className="form-field"><span>Automatic action</span><select value={draft.automatic_mode} onChange={e => update("automatic_mode", e.target.value as Workspace["automatic_mode"])}><option value="prepare">Prepare resumes only</option><option value="live">Submit using my connector</option></select></label><label className="form-field"><span>Jobs per batch</span><input type="number" min={1} max={20} value={draft.batch_limit} onChange={e => update("batch_limit", Number(e.target.value))} /></label><label className="form-field"><span>Submission connector URL</span><input value={draft.connector_url} onChange={e => update("connector_url", e.target.value)} placeholder="https://my-connector.example/apply" /></label><label className="form-field"><span>Connector token</span><input type="password" autoComplete="off" value={connectorToken} onChange={e => setConnectorToken(e.target.value)} placeholder="Session only" /></label></div><p>A connector must return an actual submission receipt. Prepared resumes are never marked as submitted. Employer outcomes come from you or an authenticated response.</p></details></section>
      <div className="settings-save"><span><ShieldCheck size={16} /> Your data stays in your workspace</span><button className="primary-button" disabled={busy || (onboarding && (!workspace.ai_ready || !connectionMatches))}>{busy ? "Saving…" : onboarding ? "Create my workspace" : "Save preferences"}<ArrowRight size={16} /></button></div>
    </form>
  </section>;
}
