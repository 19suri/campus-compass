import { useEffect, useState } from "react";
import { Bell, Check, X } from "lucide-react";
import { api, type NotificationInbox, type OpeningNotification } from "./api";

export default function Notifications({ onOpenJob }: { onOpenJob: (id: number) => void }) {
  const [open, setOpen] = useState(false);
  const [inbox, setInbox] = useState<NotificationInbox>({ unread_count: 0, total_count: 0, items: [] });
  const [limit, setLimit] = useState(50);
  const [error, setError] = useState("");
  const [desktop, setDesktop] = useState(localStorage.getItem("desktop-alerts") === "true");
  useEffect(() => {
    let active = true;
    async function poll() {
      try {
        const next = await api.getNotifications(limit);
        if (!active) return;
        setInbox(next); setError("");
        const lastSeen = Number(localStorage.getItem("last-desktop-opening") || 0);
        const maxId = Math.max(0, ...next.items.map(item => item.id));
        const fresh = next.items.filter(item => !item.read && item.id > lastSeen);
        if (desktop && "Notification" in window && Notification.permission === "granted" && fresh.length) {
          try {
            const alert = new Notification(`${fresh.length} newly discovered student opening${fresh.length === 1 ? "" : "s"}`, {
              body: `${fresh[0].title} · ${fresh[0].company}`, tag: "campus-compass-openings",
            });
            alert.onclick = () => { window.focus(); setOpen(true); alert.close(); };
          } catch { /* The persistent inbox still works where desktop notifications are unsupported. */ }
        }
        if (maxId > lastSeen) localStorage.setItem("last-desktop-opening", String(maxId));
      } catch { if (active) setError("Could not update notifications. Retrying in one minute."); }
    }
    void poll();
    const timer = window.setInterval(poll, 60000);
    return () => { active = false; window.clearInterval(timer); };
  }, [desktop, limit]);

  async function toggleDesktop() {
    if (desktop) { setDesktop(false); localStorage.setItem("desktop-alerts", "false"); return; }
    if (!("Notification" in window)) { setError("This browser does not support desktop alerts. Use the notification inbox."); return; }
    const permission = await Notification.requestPermission();
    if (permission !== "granted") { setError("Desktop permission was not granted. Your in-app inbox remains available."); return; }
    localStorage.setItem("desktop-alerts", "true"); setDesktop(true); setError("");
  }
  async function showJob(item: OpeningNotification) {
    try {
      await api.readNotification(item.id);
      setInbox(await api.getNotifications(limit));
      setOpen(false); onOpenJob(item.job_id);
    } catch { setError("Could not mark this alert as read. Please try again."); }
  }
  async function markAll() {
    try { await api.readAllNotifications(); setInbox(await api.getNotifications(limit)); }
    catch { setError("Could not update the inbox."); }
  }
  return <div className="notification-anchor">
    <button className="notification-bell" aria-label={`Notifications, ${inbox.unread_count} unread`} aria-expanded={open} onClick={() => setOpen(value => !value)}><Bell size={18} />{inbox.unread_count > 0 && <span>{inbox.unread_count > 99 ? "99+" : inbox.unread_count}</span>}</button>
    {open && <section className="notification-panel" aria-label="Opening notifications">
      <div className="notification-heading"><div><h2>New opportunities</h2><p>{inbox.unread_count} unread · B.Tech student openings</p></div><button className="icon-button" aria-label="Close notifications" onClick={() => setOpen(false)}><X size={17} /></button></div>
      <p className="notification-explainer">Alerts appear when the app discovers a qualifying listing. Sources are checked hourly or every six hours while the backend runs; this inbox updates every minute.</p>
      <div className="notification-actions"><button className="text-button" onClick={toggleDesktop}>{desktop ? "Disable desktop alerts" : "Enable desktop alerts"}</button><button className="text-button" disabled={!inbox.unread_count} onClick={markAll}><Check size={13} /> Mark all read</button></div>
      {error && <p role="alert" className="notification-error">{error}</p>}
      <div className="notification-items">{inbox.items.length ? inbox.items.map(item => <button key={item.id} className={`notification-item ${item.read ? "read" : "unread"}`} onClick={() => showJob(item)}><strong>{item.title}</strong><span>{item.company} · {item.location}</span><small>{item.source} · Found {new Date(item.created_at).toLocaleString()}</small></button>) : <div className="notification-empty"><Bell size={23} /><strong>You’re all caught up</strong><p>Newly discovered openings for your saved study stage will appear here.</p></div>}</div>
      <small className="notification-footnote">Keep the backend running for checks and the browser open for desktop alerts. “Newly discovered” does not mean newly posted.</small>
      {inbox.items.length < inbox.total_count && limit < 500 && <button className="text-button" onClick={() => setLimit(value => Math.min(value + 50, 500))}>Show older alerts ({inbox.items.length} of {inbox.total_count})</button>}
    </section>}
  </div>;
}
