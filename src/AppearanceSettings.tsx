import { useState } from "react";
type Appearance = { palette: "light" | "paper" | "contrast"; scale: "100" | "112" | "125"; density: "comfortable" | "compact"; accent: "forest" | "blue" | "plum" };
const defaults: Appearance = { palette: "light", scale: "100", density: "comfortable", accent: "forest" };
const key = "campus-compass-appearance";
function read(): Appearance {
  try {
    const saved = JSON.parse(localStorage.getItem(key) || "{}");
    return { palette: ["light", "paper", "contrast"].includes(saved.palette) ? saved.palette : defaults.palette,
      scale: ["100", "112", "125"].includes(saved.scale) ? saved.scale : defaults.scale,
      density: saved.density === "compact" ? "compact" : "comfortable",
      accent: ["forest", "blue", "plum"].includes(saved.accent) ? saved.accent : defaults.accent };
  } catch { return defaults; }
}
function apply(value: Appearance) {
  Object.assign(document.documentElement.dataset, { palette: value.palette, density: value.density, accent: value.accent });
  document.documentElement.style.setProperty("--ui-scale", String(Number(value.scale) / 100));
}
export function initializeAppearance() {
  apply(read());
  window.addEventListener("storage", event => { if (event.key === key) apply(read()); });
}
export default function AppearanceSettings() {
  const [value, setValue] = useState(read);
  const [message, setMessage] = useState("");
  function update(next: Appearance) {
    setValue(next); apply(next);
    try { localStorage.setItem(key, JSON.stringify(next)); setMessage("Saved for this browser. Preview applied."); }
    catch { setMessage("Preview applied. Browser storage is unavailable; this choice will reset on reload."); }
  }
  return <section className="settings-card appearance-settings" id="appearance"><div className="settings-section-title"><div><span className="setup-badge">MAKE IT COMFORTABLE</span><h2>Appearance & readability</h2><p>Changes apply immediately across the app and stay in this browser.</p></div></div>
    <div className="form-grid">
      <label className="form-field"><span>Page colours</span><select value={value.palette} onChange={e => update({ ...value, palette: e.target.value as Appearance["palette"] })}><option value="light">Clean white</option><option value="paper">Warm paper</option><option value="contrast">High contrast</option></select></label>
      <label className="form-field"><span>Reading size</span><select value={value.scale} onChange={e => update({ ...value, scale: e.target.value as Appearance["scale"] })}><option value="100">Standard</option><option value="112">Larger · 112%</option><option value="125">Largest · 125%</option></select></label>
      <label className="form-field"><span>Spacing</span><select value={value.density} onChange={e => update({ ...value, density: e.target.value as Appearance["density"] })}><option value="comfortable">Comfortable</option><option value="compact">Compact</option></select></label>
      <label className="form-field"><span>Accent colour</span><select value={value.accent} onChange={e => update({ ...value, accent: e.target.value as Appearance["accent"] })}><option value="forest">Forest</option><option value="blue">Blue</option><option value="plum">Plum</option></select></label>
    </div><p role="status">{message || "Choose the look that helps you focus."}</p><button className="text-button" type="button" onClick={() => update(defaults)}>Restore defaults</button>
  </section>;
}
