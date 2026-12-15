import { useEffect, useState } from "react";
import { Download, FolderSearch, Play, RefreshCw, Square } from "lucide-react";
import { request } from "./api";

export type LocalService = { name: string; base_url: string; available: boolean; models: string[] };
type LocalFile = { id: string; path: string; name: string; size_gb?: number; architecture?: string };
type Scan = { models: LocalFile[]; runtimes: LocalFile[]; roots: string[]; limited: boolean; notices: string[]; message: string };
type Status = { state: "stopped" | "loading" | "running" | "failed"; message?: string; name?: string; elapsed_seconds?: number };
let pendingScan: Promise<Scan> | null = null;
function scanFolders() {
  if (!pendingScan) pendingScan = request<Scan>("/api/workspace/device-ai/scan").finally(() => { pendingScan = null; });
  return pendingScan;
}

export default function LocalModelSetup({ services, refresh, choose, changed, disabled }: {
  services: LocalService[]; refresh: () => Promise<void>; choose: (url: string, model: string) => void; changed: () => Promise<void>; disabled: boolean;
}) {
  const [scan, setScan] = useState<Scan | null>(null);
  const [scanning, setScanning] = useState(false);
  const [model, setModel] = useState("");
  const [runtime, setRuntime] = useState("");
  const [status, setStatus] = useState<Status>({ state: "stopped" });
  const [error, setError] = useState("");
  const [working, setWorking] = useState(false);
  async function find() {
    setScanning(true); setError("");
    try {
      const result = await scanFolders();
      setScan(result); setModel(result.models[0]?.id || ""); setRuntime(result.runtimes[0]?.id || "");
      await refresh();
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not scan local folders."); }
    finally { setScanning(false); }
  }
  useEffect(() => { void find(); }, []);
  useEffect(() => {
    let cancelled = false;
    async function poll() {
      try { const result = await request<Status>("/api/workspace/device-ai/status"); if (!cancelled) setStatus(result); }
      catch { if (!cancelled) setError("Could not check the model server. Check the backend connection."); }
    }
    void poll(); const timer = window.setInterval(poll, 2500);
    return () => { cancelled = true; window.clearInterval(timer); };
  }, []);
  async function start() {
    setWorking(true); setError("");
    try {
      await request("/api/workspace/device-ai/start", { method: "POST", body: JSON.stringify({ model_id: model, runtime_id: runtime }) });
      setStatus({ state: "loading" });
      choose("http://127.0.0.1:8084/v1", "campus-local");
      await changed();
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not start the model."); }
    finally { setWorking(false); }
  }
  async function stop() {
    setWorking(true); setError("");
    try { await request("/api/workspace/device-ai/stop", { method: "POST" }); setStatus({ state: "stopped" }); await changed(); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Could not stop the model."); }
    finally { setWorking(false); }
  }
  const running = status.state === "running" || status.state === "loading";
  const downloads = <div className="model-download-grid">
    <article><span className="setup-badge">SMALLER DOWNLOAD</span><h4>Qwen2.5 1.5B Instruct</h4><p>Single-file Q4_K_M GGUF. About 1 GB on disk; running it needs additional memory. A lightweight starting point.</p><a className="profile-shortcut" href="https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf?download=true" target="_blank" rel="noreferrer"><Download size={16} /> Download 1.5B GGUF</a><p><a href="https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF" target="_blank" rel="noreferrer">Publisher details & license</a></p></article>
    <article><span className="setup-badge">LARGER MODEL</span><h4>Qwen2.5 3B Instruct</h4><p>Single-file Q4_K_M GGUF. About 2 GB on disk; inference uses additional RAM. Try it when more memory is available.</p><a className="profile-shortcut" href="https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/qwen2.5-3b-instruct-q4_k_m.gguf?download=true" target="_blank" rel="noreferrer"><Download size={16} /> Download 3B GGUF</a><p><a href="https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF" target="_blank" rel="noreferrer">Publisher details & license</a></p></article>
  </div>;
  return <div className="local-setup">
    <div className="setup-section-heading"><div><span className="setup-badge">1 · FIND A MODEL</span><h3>Your computer, your AI</h3><p>We check your Desktop, Downloads and common model folders. Only model metadata and runtime locations are inspected.</p></div><button className="profile-shortcut" type="button" disabled={scanning || disabled || working} onClick={find}><FolderSearch size={16} /> {scanning ? "Scanning…" : "Scan again"}</button></div>
    {error && <p className="flash-message error-message" role="alert">{error}</p>}
    <div aria-live="polite">
      {scanning && <p>Looking for downloaded chat models…</p>}
      {scan && !scanning && <p className="scan-summary">{scan.models.length ? `${scan.models.length} GGUF chat model candidate${scan.models.length === 1 ? "" : "s"} found.` : "No compatible GGUF chat model found in the checked folders."} {scan.limited && "The scan reached its time or file limit. Put your model in Desktop/AI Models and scan again."}</p>}
    </div>
    {services.some(s => s.models.length) && <div className="running-models"><h4>Already available from a local server</h4>{services.flatMap(service => service.models.map(name => <button className="profile-shortcut" type="button" key={`${service.name}:${name}`} disabled={disabled} onClick={() => choose(service.base_url, name)}>{service.name} · {name}</button>))}<small>Choose a text/chat model, then test below. A listed name alone does not verify compatibility.</small></div>}
    {scan && scan.models.length > 0 && <div className="form-grid">
      <label className="form-field full-width"><span>Downloaded chat model</span><select value={model} disabled={running || working} onChange={e => setModel(e.target.value)}>{scan.models.map(file => <option key={file.id} value={file.id}>{file.name} · {file.size_gb} GB</option>)}</select><small className="file-location">{scan.models.find(file => file.id === model)?.path}</small></label>
      <label className="form-field full-width"><span>llama.cpp runtime</span><select value={runtime} disabled={running || working} onChange={e => setRuntime(e.target.value)}><option value="">Choose a trusted runtime</option>{scan.runtimes.map(file => <option key={file.id} value={file.id}>{file.path}</option>)}</select></label>
      <p className="full-width">Review the runtime path before starting. The app launches that executable locally using CPU. Files remain where you downloaded them.</p>
      <button className="primary-button" type="button" disabled={!model || !runtime || running || working || disabled} onClick={start}><Play size={16} /> Start selected model</button>
    </div>}
    {running && <div className="model-runtime-status" role="status"><div><strong>{status.state === "loading" ? "Loading your model…" : "Model server is running"}</strong><p>{status.state === "loading" ? `Loading can take several minutes. ${status.elapsed_seconds || 0}s elapsed.` : "Connection selected. Run the JSON test below to verify it."}</p></div><button className="profile-shortcut" type="button" disabled={working} onClick={stop}><Square size={15} /> Stop model</button></div>}
    {status.state === "failed" && <p className="flash-message error-message" role="alert">{status.message}</p>}
    {scan && scan.runtimes.length === 0 && <div className="runtime-download"><h4>Install the local model runner</h4><p>Download the llama.cpp release for your computer and extract the complete archive into Desktop/AI Models/runtime. On Windows, choose a Windows CPU build to start. Then scan again.</p><a className="profile-shortcut" href="https://github.com/ggml-org/llama.cpp/releases" target="_blank" rel="noreferrer"><Download size={16} /> Get llama.cpp</a><p>Alternatively, install <a href="https://lmstudio.ai/download" target="_blank" rel="noreferrer">LM Studio</a>, load your GGUF and start its local server on port 1234.</p></div>}
    {scan && scan.models.length === 0 ? <div className="download-help"><h3>Download a compatible model</h3><p>Save a single-file Q4_K_M instruction GGUF into <strong>Desktop/AI Models</strong>, then click Scan again. Avoid embeddings, vision adapters and incomplete or split downloads. Review the publisher’s license before downloading.</p>{downloads}<p>These models support the local runtime; available memory and a successful JSON test determine whether they work on your computer.</p></div> : <details><summary>Download another model</summary>{downloads}</details>}
    {scan && <details><summary>Scan details and excluded files</summary><p>Scan is limited to 9 folder levels, 40,000 entries and approximately 8 seconds. Links and development dependency folders are skipped.</p><ul>{scan.roots.map(root => <li className="file-location" key={root}>{root}</li>)}</ul>{scan.notices.map((notice, i) => <p key={i}>{notice}</p>)}<p>{scan.message}</p><button type="button" className="text-button" onClick={refresh}><RefreshCw size={14} /> Refresh running servers</button></details>}
  </div>;
}
