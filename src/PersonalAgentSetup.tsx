import { useEffect, useState } from "react";
import { api, request, type Workspace } from "./api";

export default function PersonalAgentSetup({ workspace, onChanged, selectAgent, selectModel, busy }: {
  workspace: Workspace; onChanged: (workspace: Workspace) => void;
  selectAgent: () => Promise<void>; selectModel: () => void; busy: boolean;
}) {
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    const timer = window.setInterval(async () => {
      try {
        const saved = await api.getWorkspace();
        if (active && (saved.ai_provider !== workspace.ai_provider || saved.ai_ready !== workspace.ai_ready || saved.agent_client !== workspace.agent_client)) onChanged(saved);
      } catch { /* The normal page error handling covers backend availability. */ }
    }, 5000);
    return () => { active = false; window.clearInterval(timer); };
  }, [workspace.ai_provider, workspace.ai_ready, workspace.agent_client]);
  async function disconnect() {
    try { await request("/api/workspace/agent-disconnect", { method: "POST" }); onChanged(await api.getWorkspace()); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not disconnect."); }
  }
  return <section className="settings-card" id="personal-agent">
    <span className="setup-badge">CHOOSE YOUR INTELLIGENCE</span><h2>Your own Codex or Claude Code</h2>
    <p>Connect the Campus Compass plugin to your personal coding agent. Your agent reasons in its own session and uses this app to validate resume facts, prepare drafts and track evidence.</p>
    <div className="connection-presets"><button className="profile-shortcut" type="button" disabled={busy} onClick={selectAgent}>Use my personal agent</button><button className="profile-shortcut" type="button" disabled={busy} onClick={selectModel}>Use a local model or API</button></div>
    {workspace.ai_provider === "external_agent" && <>
      <p role="status">{workspace.ai_ready ? `Agent connected: ${workspace.agent_client || "personal agent"}.` : "Waiting for your agent to connect. Selecting this option alone does not connect a session."}</p>
      <ol><li>From the project folder install <code>requirements-agent.txt</code> using your virtual environment.</li><li>Run <code>python scripts/build_agent_plugin.py</code> using that same environment. Follow <a href="https://github.com/19suri/campus-compass/blob/main/AGENT_INTEGRATIONS.md" target="_blank" rel="noreferrer">Codex / Claude Code installation instructions</a>.</li><li>In the host, ask: “Connect my Campus Compass workspace, read my career goals, and prepare matching internships using only my existing resume facts.”</li></ol>
      <p>Your ChatGPT/Claude session stays in its host; no subscription cookie or provider key is copied into this app. Resume data used by the agent is shared with that host/model under its privacy settings. This local plugin requires a desktop/CLI client with local MCP support; ChatGPT web cannot directly access this loopback server.</p>
      <p>The connection lasts one hour and resets after backend restart. Reconnect in the agent when needed. Background applying is driven by your active agent session; no unattended cross-company browser automation is created.</p>
      {workspace.ai_ready && <button className="text-button" type="button" onClick={disconnect}>Disconnect personal agent</button>}
    </>}
    {error && <p role="alert">{error}</p>}
  </section>;
}
