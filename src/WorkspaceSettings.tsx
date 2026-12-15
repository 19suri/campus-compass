import { useEffect, useState } from "react";
import { ArrowRight, Building2, Check, Cpu, ImagePlus, KeyRound, RefreshCw, Rocket, ShieldCheck, Sparkles, UserRound } from "lucide-react";
import { api, request, type Workspace } from "./api";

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
  const [draft, setDraft] = useState<Workspace>(onboarding && workspace.ai_provider !== "compatible" ? { ...workspace, ai_provider: "compatible", automatic_enabled: false } : workspace);
  const [services, setServices] = useState<LocalService[]>([]);
  const [localModels, setLocalModels] = useState<string[]>([]);
  const [providerModels, setProviderModels] = useState<string[]>([]);
  const [listingModels, setListingModels] = useState(false);
  const [ollamaMessage, setOllamaMessage] = useState("");
  const [refreshingModels, setRefreshingModels] = useState(false);
  const [aiKey, setAiKey] = useState("");
  const [connectorToken, setConnectorToken] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const usingOllama = isLocalOllama(draft.ai_base_url);
  async function refreshModels() {
    setRefreshingModels(true);
    try {
      const result = await request<{ services: LocalService[]; message: string }>("/api/workspace/ai-discovery");
      setServices(result.services);
      const ollama = result.services.find(service => service.name === "Ollama");
      setLocalModels(ollama?.models || []);
      setOllamaMessage(result.message);
    } catch { setOllamaMessage("Could not detect models. Check that the local backend is running."); }
    finally { setRefreshingModels(false); }
  }
  useEffect(() => { void refreshModels(); }, []);
  function chooseConnection(base: string, model = "") {
    setDraft(current => ({ ...current, ai_provider: "compatible", ai_base_url: base, ai_model: model, automatic_enabled: false }));
    setAiKey(""); setProviderModels([]); setMessage("");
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
      if (onboarding && !workspace.ai_ready) throw new Error("Test your local model or API connection successfully before continuing.");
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
  const modelPicker = <div className="ai-discovery-panel"><strong>Models for the selected connection</strong><button className="profile-shortcut" type="button" disabled={busy} onClick={listProviderModels}><RefreshCw size={15} /> {listingModels ? "Loading models..." : "List available models"}</button><p>Listing does not save settings or enable automation. Enter the corresponding personal API key or local server token below first. A listed model must still pass the connection test.</p>{providerModels.length > 0 && <select aria-label="Select provider model" value={providerModels.includes(draft.ai_model) ? draft.ai_model : ""} onChange={event => update("ai_model", event.target.value)}><option value="">Choose a text/chat model, then test it</option>{providerModels.map(model => <option key={model} value={model}>{model}</option>)}</select>}</div>;
  return <section className={onboarding ? "onboarding-shell" : "page-container settings-page"}>
    {onboarding && <div className="onboarding-brand"><span className="brand-mark"><ArrowRight size={20} /></span>campuscompass <span>PERSONAL EDITION</span></div>}
    <div className="page-heading"><div><div className="eyebrow"><ShieldCheck size={14} /> YOUR WORKSPACE. YOUR MODEL. YOUR NEXT STEP.</div><h1>{onboarding ? <>Make it <span className="serif-accent">yours.</span></> : <>Your workspace, <span className="serif-accent">your rules.</span></>}</h1><p className="page-subtitle">A private local career tool. Every person runs their own copy and connects their own AI.</p></div></div>
    {onboarding && <div className="ai-discovery-panel"><strong>A working AI connection is required</strong><p>Choose a running local text model or enter your own cloud API key and model ID. Click Test my model connection, then Create my workspace. The optional guide can be skipped; this connection check cannot. Cloud checks may incur a small API charge.</p><p role="status">{workspace.ai_ready ? "Connection verified. You can continue." : "Connection not verified. Configure and test below."}</p></div>}
    {error && <div className="flash-message error-message" role="alert">{error}</div>}{message && <div className="flash-message success-message" role="status">{message}</div>}
    <form onSubmit={save} className="settings-form">
      <section className="settings-card"><div className="settings-section-title"><UserRound size={20} /><div><h2>Your personal profile</h2><p>This is local setup, with no hosted account or shared login.</p></div></div><div className="identity-editor"><Avatar workspace={draft} className="profile-avatar" /><div><label className="upload-avatar"><ImagePlus size={15} /> Change photo<input type="file" accept="image/png,image/jpeg,image/webp" onChange={event => upload(event.target.files?.[0])} /></label>{draft.avatar && <button className="text-button" type="button" onClick={() => update("avatar", "")}>Use initials instead</button>}<small>Saved only in your local database.</small></div></div><div className="form-grid"><label className="form-field"><span>What should we call you?</span><input required maxLength={100} value={draft.display_name} onChange={event => update("display_name", event.target.value)} placeholder="Your name" /></label><label className="form-field"><span>Avatar colour</span><select value={draft.avatar_color} onChange={event => update("avatar_color", event.target.value as Workspace["avatar_color"])}>{["forest", "indigo", "amber", "rose"].map(color => <option key={color}>{color}</option>)}</select></label></div></section>
      <section className="settings-card"><div className="settings-section-title"><Rocket size={20} /><div><h2>Where do you want to begin?</h2><p>Your preference ranks matching jobs and application batches. Unclassified employers remain visible.</p></div></div><div className="preference-cards">{([{ value: "startups", title: "Startups", text: "Small teams, broad ownership, room to build.", icon: Rocket }, { value: "established", title: "Established companies", text: "Structured teams, graduate programmes, scale.", icon: Building2 }, { value: "both", title: "Open to both", text: "Start with the opportunity that fits you.", icon: Sparkles }] as const).map(choice => <button className={`preference-card ${draft.company_priority === choice.value ? "selected" : ""}`} key={choice.value} type="button" onClick={() => update("company_priority", choice.value)} aria-pressed={draft.company_priority === choice.value}><choice.icon size={23} /><strong>{choice.title}</strong><span>{choice.text}</span>{draft.company_priority === choice.value && <Check size={15} />}</button>)}</div><p className="settings-footnote">Big Four employers are classified as established. Other employers stay unknown unless the source provides a classification or you label them in Discover.</p></section>
      <section className="settings-card"><div className="settings-section-title"><Cpu size={20} /><div><h2>Bring your own intelligence</h2><p>No developer API key is bundled, shared or billed. Choose a local model or your own OpenAI/Claude API.</p></div></div>{modelPicker}<div className="ai-discovery-panel">
        <strong>AI available on this machine</strong>
        <button className="text-button" type="button" disabled={refreshingModels || busy} onClick={refreshModels}><RefreshCw size={13} /> {refreshingModels ? "Checking..." : "Detect local AI"}</button>
        <p role="status">{ollamaMessage || "Checking Ollama, LM Studio and llama.cpp..."}</p>
        {services.map(service => <div key={service.name}><strong>{service.name}</strong>: {service.available ? service.models.length ? "Models available" : "Running, no models listed" : "Not reachable"}
          {service.models.map(model => <button className="text-button" type="button" key={model} disabled={busy} onClick={() => chooseConnection(service.base_url, model)}>Use {model}</button>)}
        </div>)}
        <details><summary>Use a downloaded GGUF model (llama.cpp)</summary>
          <p>Run a downloaded instruction/chat GGUF on this computer, including a compatible model you already use with CML. No API key is required. Keep its llama.cpp server running while using the app.</p>
          <ol><li>Get a trusted llama.cpp runtime and a text instruction/chat GGUF model. You can reuse existing files; nothing is copied or downloaded automatically.</li><li>From this project folder, run the command below with your actual file paths. CPU is the default; speed depends on your hardware.</li><li>Wait for loading to finish, click Detect local AI, choose Use campus-local, then Test my model connection and save.</li></ol>
          <pre><code>{'.\\.venv\\Scripts\\python.exe scripts/start_local_ai.py --server "C:/AI/llama-server.exe" --model "C:/AI/model.gguf"'}</code></pre>
          <button className="text-button" type="button" disabled={busy} onClick={() => chooseConnection("http://127.0.0.1:8084/v1", "campus-local")}>Use downloaded GGUF</button>
          <p>Default: <code>http://127.0.0.1:8084/v1</code>, model <code>campus-local</code>. For an existing CML server, enter its URL below and List available models to find its alias. Custom ports also work. Stop the launcher with Ctrl+C. See LOCAL_SETUP.txt for GPU and context options.</p>
          <a href="https://github.com/ggml-org/llama.cpp/releases" target="_blank" rel="noreferrer">llama.cpp releases</a>
        </details>
        <details><summary>Ollama and LM Studio setup</summary>
          <p>Install <a href="https://ollama.com/download" target="_blank" rel="noreferrer">Ollama</a>, start it, then run one of these commands yourself. Download sizes exclude runtime memory; larger contexts need more RAM. CPU works but may be slower. Test JSON support before tailoring.</p>
          <ul><li><code>ollama pull qwen2.5:3b</code> - about 1.9 GB download; a smaller starting point for structured selection.</li><li><code>ollama pull qwen2.5:7b</code> - about 4.7 GB download; try when more memory is available.</li><li><code>ollama pull llama3.2:3b</code> - about 2 GB download; another lightweight text option.</li></ul>
          <p>Refresh detection after downloading. For <a href="https://lmstudio.ai" target="_blank" rel="noreferrer">LM Studio</a>, load an instruction model and start its local server on port 1234. Detected models can include models unsuitable for chat; the connection test verifies a small JSON response.</p>
          <a href="https://ollama.com/library/qwen2.5" target="_blank" rel="noreferrer">Qwen model details</a>{" / "}<a href="https://ollama.com/library/llama3.2" target="_blank" rel="noreferrer">Llama model details</a>
        </details>
        <div><strong>Or connect your own cloud API</strong><p>The app and database run locally. Cloud AI sends work content to your provider and needs internet and separately billed API access. A ChatGPT or Claude chat subscription is not an API key.</p>
        <button className="text-button" type="button" disabled={busy} onClick={() => chooseConnection("https://api.openai.com/v1")}>Use OpenAI API</button>
        <button className="text-button" type="button" disabled={busy} onClick={() => chooseConnection("https://api.anthropic.com/v1")}>Use Claude API</button>
        <button className="text-button" type="button" disabled={busy} onClick={() => chooseConnection("http://localhost:11434/v1")}>Use Ollama</button><button className="text-button" type="button" disabled={busy} onClick={() => chooseConnection("http://localhost:1234/v1")}>Use LM Studio</button>
        <p>Enter an available model ID from your provider and that provider's API key below, then test the connection.</p></div>
      </div><div className="form-grid"><label className="form-field full-width"><span>AI connection</span><select disabled={busy} value={draft.ai_base_url === "https://api.openai.com/v1" ? "openai" : draft.ai_base_url === "https://api.anthropic.com/v1" ? "claude" : /:1234(?:\/|$)/.test(draft.ai_base_url) ? "lmstudio" : isLocalOllama(draft.ai_base_url) ? "ollama" : draft.ai_base_url === "http://127.0.0.1:8084/v1" ? "gguf" : "custom"} onChange={event => chooseConnection(({ gguf: "http://127.0.0.1:8084/v1", custom: draft.ai_base_url, ollama: "http://localhost:11434/v1", lmstudio: "http://localhost:1234/v1", openai: "https://api.openai.com/v1", claude: "https://api.anthropic.com/v1" })[event.target.value as "gguf" | "custom" | "ollama" | "lmstudio" | "openai" | "claude"])}><option value="gguf">Local AI - downloaded GGUF (llama.cpp)</option><option value="custom">Custom local server (enter URL below)</option><option value="ollama">Local AI - Ollama</option><option value="lmstudio">Local AI - LM Studio</option><option value="openai">OpenAI API (ChatGPT models)</option><option value="claude">Claude API</option></select></label>{draft.ai_provider === "compatible" && <><label className="form-field"><span>Your API base URL</span><input required value={draft.ai_base_url} onChange={event => update("ai_base_url", event.target.value)} placeholder="http://localhost:11434/v1" /></label><label className="form-field"><span>Your model name</span><input list="provider-model-list" value={draft.ai_model} onChange={event => update("ai_model", event.target.value)} placeholder="A model installed locally or offered by your provider" /></label>{usingOllama && <div className="local-model-picker full-width"><div className="local-model-picker-heading"><strong>Installed Ollama models</strong><button className="text-button" type="button" disabled={refreshingModels || busy} onClick={refreshModels}><RefreshCw size={13} /> {refreshingModels ? "Refreshing..." : "Refresh installed models"}</button></div>{localModels.length > 0 && <select aria-label="Choose installed Ollama model" value={localModels.includes(draft.ai_model) ? draft.ai_model : ""} onChange={event => { if (event.target.value) update("ai_model", event.target.value); }}><option value="">Choose a model installed on this machine</option>{localModels.map(model => <option key={model} value={model}>{model}</option>)}</select>}<small>Refreshing the list does not change or download your model.</small></div>}<label className="form-field full-width"><span>Your personal API key <small>{draft.ai_key_present ? "A key is available on this machine" : "Optional for local AI"}</small></span><input type="password" autoComplete="off" value={aiKey} onChange={event => setAiKey(event.target.value)} placeholder="Session only; never saved in the database" /></label><button className="profile-shortcut" type="button" disabled={busy} onClick={testConnection}><KeyRound size={15} /> Test my model connection</button></>}{draft.ai_provider === "external_agent" && <div className="agent-instructions full-width"><strong>Any agent that can call HTTP tools can drive this workspace.</strong><p>Get pending jobs from <code>/api/agent/tasks</code>, return existing-fact selection indices, then prepare or submit through <code>/api/autopilot/run</code>. Your agent uses its own model credentials.</p><a href="http://127.0.0.1:8000/docs" target="_blank" rel="noreferrer">Open local API reference ↗</a><small>See docs/AGENT_API.md and examples/personal_agent.py in the repository.</small></div>}</div><datalist id="provider-model-list">{[...new Set([...providerModels, ...(usingOllama ? localModels : [])])].map(model => <option key={model} value={model} />)}</datalist>{draft.ai_provider === "compatible" && usingOllama && <p className="settings-footnote">{ollamaMessage} Install from ollama.com, start Ollama, and choose a downloaded model. Verify the configured model before entering the workspace.</p>}<details className="model-switch-help"><summary>Connect Ollama, LM Studio, OpenAI or Claude</summary><ol><li>Ollama: start its server, download a text model and use port 11434.</li><li>LM Studio: download and load a text model. In Developer, start the server on port 1234. Enter its API token if authentication is enabled.</li><li>OpenAI / Claude: select the provider and enter your own developer API key.</li><li>List models or enter a model ID, then test the connection. Re-enable automation and save when ready.</li></ol><p>Only local loopback AI or official OpenAI/Claude APIs are supported. See LOCAL_SETUP.txt for commands. Regenerate unsent drafts to use a new model.</p></details><p className="settings-footnote">Tailoring keeps contact and education details and selects existing skills, projects and experience. For a remote model, resume work content and the job description go to the provider you configure. API costs belong to your own provider account. Session keys disappear when the backend restarts; use your private .env for persistence.</p></section>
      <section className="settings-card"><div className="settings-section-title"><ShieldCheck size={20} /><div><h2>Application automation</h2><p>Prepare a filtered resume automatically, or submit through your own company connector.</p></div></div><div className="form-grid"><label className="form-field full-width toggle-field"><input type="checkbox" checked={draft.automatic_enabled} disabled={!workspace.ai_ready || draft.ai_provider !== "compatible"} onChange={event => update("automatic_enabled", event.target.checked)} /><span>Process new matching jobs in the background <small>Hourly, while the backend runs. Uses the saved master resume and my settings.</small></span></label><label className="form-field"><span>Automatic action</span><select value={draft.automatic_mode} onChange={event => update("automatic_mode", event.target.value as Workspace["automatic_mode"])}><option value="prepare">Prepare tailored resumes · no submission</option><option value="live">Submit using my connector</option></select></label><label className="form-field"><span>Maximum jobs per batch</span><input type="number" min={1} max={20} value={draft.batch_limit} onChange={event => update("batch_limit", Number(event.target.value))} /></label><label className="form-field"><span>My submission connector URL</span><input value={draft.connector_url} onChange={event => update("connector_url", event.target.value)} placeholder="https://my-connector.example/apply" /></label><label className="form-field"><span>My connector token <small>Session only</small></span><input type="password" autoComplete="off" value={connectorToken} onChange={event => setConnectorToken(event.target.value)} placeholder="Leave blank to retain the configured token" /></label></div><p className="settings-footnote">A connector must actually support the target company's system and return a submission reference. Rejection and interview updates come from you, your agent, or an optional ATS status connector. The app does not infer employer decisions.</p></section>
      <div className="settings-save"><span><ShieldCheck size={15} /> Personal local workspace · credentials stay on your machine</span><button className="primary-button" disabled={busy || (onboarding && (!workspace.ai_ready || draft.ai_provider !== workspace.ai_provider || draft.ai_base_url !== workspace.ai_base_url || draft.ai_model !== workspace.ai_model || !!aiKey))}>{busy ? "Saving..." : onboarding ? <>Create my workspace <ArrowRight size={16} /></> : <><Check size={16} /> Save preferences</>}</button></div>
    </form>
  </section>;
}
