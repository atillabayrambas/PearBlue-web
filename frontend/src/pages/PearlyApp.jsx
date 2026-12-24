import React, { useEffect, useRef, useState, useCallback } from "react";
import { MessageSquare, Plus, Trash2, SendHorizontal, Bot, Settings, ShieldCheck, X } from "lucide-react";

const API = process.env.REACT_APP_PEARY_BASE || "https://login.pearblue.nl/api";
const TOKEN = process.env.REACT_APP_PEARY_SERVICE_TOKEN || "";
const LS = "pearly_sessions_v1";

// Model-lijst → herkomst + taakprofiel. RouteLLM kiest hieruit automatisch.
// AVG/AVG-principe: voor Europeanen vallen alleen EU-modellen (EU-datacenters)
// binnen bereik — dat blijft de standaard (`euOnly` staat altijd aan).
const MODELS = [
  { key: "mistral", ctry: "EU", flag: "🇪🇺", name: "Mistral", eu: true,  tags: ["chat", "tekst", "zakelijk"] },
  { key: "llama",   ctry: "EU", flag: "🇪🇺", name: "Llama 3 (EU)", eu: true, tags: ["chat", "tekst"] },
  { key: "gemini",  ctry: "EU", flag: "🇪🇺", name: "Gemini (Ierland)", eu: true, tags: ["multi", "beeld", "video"] },
  { key: "deepseek",ctry: "CN", flag: "🇨🇳", name: "DeepSeek", eu: false, tags: ["code", "chat", "goedkoop"] },
  { key: "qwen",    ctry: "CN", flag: "🇨🇳", name: "Qwen", eu: false, tags: ["tekst", "goedkoop"] },
  { key: "kimi",    ctry: "CN", flag: "🇨🇳", name: "Kimi", eu: false, tags: ["tekst"] },
  { key: "gpt6",    ctry: "US", flag: "🇺🇸", name: "GPT-6 · Sol", eu: false, tags: ["chat", "tekst", "top"] },
  { key: "claude",  ctry: "US", flag: "🇺🇸", name: "Claude Sonnet", eu: false, tags: ["tekst", "top"] },
  { key: "clopus",  ctry: "US", flag: "🇺🇸", name: "Claude Opus", eu: false, tags: ["tekst", "top"] },
];

const pickByTask = (task) => {
  // RouteLLM: automatisch best passende dienst. Altijd EU-only
  // (AVG-gedreven) zolang `euOnly` actief is.
  const eu = MODELS.filter((m) => m.eu);
  if (/(code|bug|debug|fout)/i.test(task || "")) return eu.find((m) => m.name.includes("Gemini")) || eu[0];
  if (/(beeld|foto|design|image|afbeelding)/i.test(task || "")) return eu.find((m) => m.tags.includes("beeld")) || eu[0];
  return eu[0]; // default: beste EU-keuze voor chat/tekst
};

const TaskFromMessage = (txt) => {
  if (/(code|bug|debug|javascript|python)/i.test(txt || "")) return "code";
  if (/(beeld|foto|design|afbeelding|logo|kleur|thema)/i.test(txt || "")) return "beeld";
  return "chat";
};

const WELCOME = {
  role: "assistant", content:
    "Hoi! Ik ben **Pearly** 🍐 — draaiend op **RouteLLM**: ik kies automatisch het best passende model per vraag, " +
    "en ben **AVG-gedreven**: voor Europese gebruikers blijven jouw data en modelkeuze binnen de EU.\n\n" +
    "Stel me een vraag, of probeer een taak als “schrijf een stuk code” of “bedenk een design”. " +
    "Via de zijbalk maak je een nieuwe chat of ga je verder waar je gebleven was."
};

export default function PearlyApp() {
  const [sessions, setSessions] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [credits, setCredits] = useState(null);
  const [route, setRoute] = useState({ auto: true, euOnly: true, model: null });
  const [showRouter, setShowRouter] = useState(false);
  const [tab, setTab] = useState("chat");
  const endRef = useRef(null);

  // laad sessies
  useEffect(() => {
    try { const s = JSON.parse(localStorage.getItem(LS) || "[]"); setSessions(s); } catch {}
  }, []);
  useEffect(() => { try { localStorage.setItem(LS, JSON.stringify(sessions)); } catch {} }, [sessions]);

  useEffect(() => {
    fetch(`${API}/ai/credits`, { headers: { "x-pear-service-token": TOKEN } })
      .then((r) => r.json()).then((d) => { if (typeof d.balance === "number") setCredits(d.balance); })
      .catch(() => {});
  }, []);

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [sessions, busy]);

  const active = sessions.find((s) => s.id === activeId) || null;

  const newChat = () => {
    const id = Date.now().toString();
    const s = { id, title: "Nieuwe chat", messages: [{ role: "assistant", content: WELCOME.content }] };
    setSessions((p) => [s, ...p]);
    setActiveId(id);
    setTab("chat");
  };
  useEffect(() => { if (!activeId && sessions.length === 0) newChat(); /* eslint-disable-next-line */ }, []);

  const del = (id) => { setSessions((p) => p.filter((s) => s.id !== id)); if (activeId === id) setActiveId(null); };

  const send = async () => {
    const text = input.trim();
    if (!text || busy || !activeId) return;
    setInput("");
    const withUser = { ...active, title: active.title === "Nieuwe chat" ? text.slice(0, 48) : active.title, messages: [...active.messages, { role: "user", content: text }] };
    setSessions((p) => p.map((s) => (s.id === activeId ? withUser : s)));
    setBusy(true);

    const history = [...active.messages, { role: "user", content: text }]
      .filter((m) => m.role !== "system").slice(-12)
      .map((m) => ({ role: m.role, content: m.content }));
    const task = TaskFromMessage(text);
    const chosen = route.auto ? pickByTask(task) : (route.model ? MODELS.find((m) => m.key === route.model) : pickByTask(task));

    try {
      const res = await fetch(`${API}/peary/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "x-pear-service-token": TOKEN, "x-pearly-route": `${task}|${route.euOnly ? "eu" : "any"}|${chosen?.key || ""}` },
        body: JSON.stringify({ message: text, history }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
      if (typeof data.credits_left === "number") setCredits(data.credits_left);
      const routed = route.auto ? `*RouteLLM · ${chosen.flag} ${chosen.name} (${chosen.eu ? "EU · AVG" : "EU-veto niet actief"})*` : "";
      setSessions((p) => p.map((s) => (s.id === activeId
        ? { ...s, messages: [...s.messages, { role: "assistant", content: data.answer, route: routed }] }
        : s)));
    } catch (e) {
      setSessions((p) => p.map((s) => (s.id === activeId
        ? { ...s, messages: [...s.messages, { role: "assistant", content: `⚠️ ${e.message || "Er ging iets mis."}` }] } : s)));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="h-screen w-screen flex bg-[var(--bg)] text-[var(--text)] overflow-hidden">
      {/* Sidebar */}
      <aside className="w-64 shrink-0 border-r border-[var(--border)] bg-surface/50 flex flex-col">
        <div className="p-4 flex items-center gap-2 border-b border-[var(--border)]">
          <div className="w-9 h-9 rounded-xl bg-pear-500 text-white flex items-center justify-center"><Bot className="h-5 w-5" /></div>
          <div className="leading-tight">
            <div className="font-bold">Pearly</div>
            <div className="text-[10px] text-muted-fg uppercase tracking-widest">by PearBlue</div>
          </div>
        </div>
        <div className="p-3">
          <button onClick={newChat} className="w-full flex items-center justify-center gap-2 btn-primary py-2.5"><Plus className="h-4 w-4" /> Nieuwe chat</button>
        </div>
        <div className="flex gap-1 px-3 pb-2 text-[12px]">
          {[["chat","Chat"],["media","Beeld"],["video","Video"],["muziek","Muziek"],["agents","Agents"],["apps","Apps"]].map(([k,label]) => (
            <button key={k} onClick={() => setTab(k)} className={`px-2 py-1 rounded-lg ${tab === k ? "bg-pear-500 text-white" : "text-muted-fg hover:bg-[var(--border)]"}`}>
              {k === "media" ? "🖼" : k === "video" ? "🎬" : k === "muziek" ? "🎵" : k === "agents" ? "🤖" : k === "apps" ? "🧩" : "💬"}{k === "chat" ? " Chat" : ""}
            </button>
          ))}
        </div>
        <div className="flex-1 overflow-y-auto px-2 pb-2">
          {sessions.map((s) => (
            <div key={s.id} onClick={() => { setActiveId(s.id); setTab("chat"); }} className={`group flex items-center gap-2 px-3 py-2 rounded-xl cursor-pointer mb-1 text-sm ${s.id === activeId ? "bg-pear-500/15 ring-1 ring-pear-500/30" : "hover:bg-[var(--border)]"}`}>
              <MessageSquare className="h-3.5 w-3.5 text-muted-fg shrink-0" />
              <span className="flex-1 truncate">{s.title}</span>
              <button onClick={(e) => { e.stopPropagation(); del(s.id); }} className="opacity-0 group-hover:opacity-100 text-muted-fg hover:text-red-400"><Trash2 className="h-3.5 w-3.5" /></button>
            </div>
          ))}
        </div>
        <div className="p-3 border-t border-[var(--border)] text-[11px] text-muted-fg flex items-center justify-between">
          <span>Pear-Credits: <strong className={credits != null && credits <= 100 ? "text-red-400" : "text-strong"}>{credits ?? "…"}</strong></span>
          <button onClick={() => setShowRouter(true)} className="hover:text-pear-400"><ShieldCheck className="h-4 w-4" /></button>
        </div>
      </aside>

      {/* Main */}
      <main className="flex-1 flex flex-col min-w-0">
        <header className="flex items-center justify-between px-6 py-3 border-b border-[var(--border)] bg-surface/40">
          <div className="flex items-center gap-3">
            <h1 className="font-heading text-lg font-semibold">Chat</h1>
            <span className="inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 ring-1 ring-emerald-500/30">
              <ShieldCheck className="h-3 w-3" /> RouteLLM · AVG — data blijft in de EU
            </span>
          </div>
          <button onClick={() => setShowRouter(true)} className="inline-flex items-center gap-1.5 text-xs btn-secondary"><Settings className="h-3.5 w-3.5" /> Model & routering</button>
        </header>

        {tab === "chat" ? (
          <div className="flex-1 overflow-y-auto px-6 py-6 max-w-3xl w-full mx-auto">
            {active?.messages.map((m, i) => (
              <div key={i} className="mb-5">
                <div className={`whitespace-pre-wrap leading-relaxed ${m.role === "user" ? "ml-auto max-w-[80%] px-4 py-2.5 rounded-2xl bg-pear-500 text-white" : "text-[var(--text)] max-w-[85%]"}`}>
                  <Formatted text={m.content} />
                </div>
                {m.route && <div className="text-[10px] text-muted-fg mt-1">{m.route}</div>}
              </div>
            ))}
            {busy && <div className="flex items-center gap-2 text-muted-fg text-sm"><span className="w-1.5 h-1.5 rounded-full bg-pear-400 animate-pulse" /> Pearly denkt…</div>}
            <div ref={endRef} />
          </div>
        ) : (
          <ComingSoon tab={tab} />
        )}

        <div className="px-6 pb-5 max-w-3xl w-full mx-auto">
          <div className="flex items-end gap-2 rounded-2xl border border-[var(--border)] bg-surface p-2 focus-within:ring-1 focus-within:ring-pear-500/50">
            <textarea value={input} rows={1} onChange={(e) => setInput(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }} placeholder="Stel Pearly een vraag…" className="flex-1 bg-transparent resize-none outline-none px-2 py-2 max-h-40" />
            <select
              value={route.auto ? "auto" : ((route.euOnly && !(MODELS.find((m) => m.key === route.model) || {}).eu) ? "auto" : route.model || "auto")}
              onChange={(e) => { const v = e.target.value; setRoute({ auto: v === "auto", model: v === "auto" ? null : v, euOnly: route.euOnly }); }}
              title="Dwing een model af — niet-EU staat bij AVG uit"
              className="h-9 w-32 sm:w-44 shrink-0 rounded-lg border border-[var(--border)] bg-surface px-1.5 text-[11px] text-strong outline-none focus:ring-1 focus:ring-pear-500/60"
            >
              <option value="auto">⚙ Auto (RouteLLM)</option>
              {MODELS.map((m) => (
                <option key={m.key} value={m.key} disabled={route.euOnly && !m.eu}>{m.flag} {m.name} — {m.ctry} (AVG)</option>
              ))}
            </select>
            <button onClick={send} disabled={busy || !input.trim()} aria-label="Verzenden" className="btn-primary h-9 w-10 p-0 flex items-center justify-center shrink-0 disabled:opacity-40"><SendHorizontal className="h-5 w-5" /></button>
          </div>
          <p className="text-[10px] text-muted-fg mt-2">RouteLLM kiest automatisch het best passende model · voor Europese gebruikers altijd EU (AVG). Gebruik de dropdown naast verzenden om een model af te dwingen.</p>
        </div>
      </main>

      {showRouter && <RouterPanel models={MODELS} route={route} setRoute={setRoute} onClose={() => setShowRouter(false)} />}
    </div>
  );
}

const Formatted = ({ text }) => {
  const parts = String(text || "").split(/\*\*(.+?)\*\*/).map((p, i) => (i % 2 === 1 ? <strong key={i}>{p}</strong> : <span key={i}>{p}</span>));
  return <>{parts}</>;
};

const ComingSoon = ({ tab }) => {
  const map = {
    media: ["Beeld & ontwerpen", "Genereer foto's en designs met geavanceerde AI (klaar om aan te koppelen).", "🖼"],
    video: ["Video", "Genereer video's met AI (klaar om aan te koppelen).", "🎬"],
    muziek: ["Muziek", "Genereer muziek zoals Suno (laagste prioriteit).", "🎵"],
    agents: ["Agents", "Koppel agents die zelf taken uitvoeren (klaar om te bouwen).", "🤖"],
    apps: ["Apps", "Bouw kleine apps & tools op basis van Pear-Credits (klaar om te bouwen).", "🧩"],
  };
  const [title, desc, icon] = map[tab] || [];
  return (
    <div className="flex-1 flex items-center justify-center">
      <div className="text-center max-w-sm px-6">
        <div className="text-5xl mb-4">{icon}</div>
        <h2 className="font-heading text-2xl font-semibold mb-2">{title}</h2>
        <p className="text-muted-fg">{desc}</p>
      </div>
    </div>
  );
};

const RouterPanel = ({ models, route, setRoute, onClose }) => (
  <div className="fixed inset-0 z-[80] bg-black/50 flex items-center justify-center p-4" onClick={onClose}>
    <div className="bg-surface rounded-2xl w-full max-w-lg p-6 relative border border-[var(--border)]" onClick={(e) => e.stopPropagation()}>
      <button onClick={onClose} className="absolute right-4 top-4 text-muted-fg hover:text-strong"><X className="h-5 w-5" /></button>
      <h2 className="font-heading text-xl font-semibold mb-1">RouteLLM & modelkeuze</h2>
      <p className="text-sm text-muted-fg mb-5">Pearly routeert automatisch naar het best passende model per taak.</p>

      <div className="space-y-3">
        <label className="flex items-start gap-3 rounded-xl border border-[var(--border)] p-3 cursor-pointer">
          <input type="checkbox" checked={route.euOnly} onChange={() => setRoute({ ...route, euOnly: !route.euOnly })} className="mt-1" />
          <div>
            <div className="text-sm font-semibold flex items-center gap-1.5"><ShieldCheck className="h-4 w-4 text-emerald-500" /> AVG-gedreven (EU-only)</div>
            <div className="text-xs text-muted-fg">Voor Europeanen blijven data & modelkeuze binnen de EU. Staat altijd aan.</div>
          </div>
        </label>

        <div>
          <div className="text-sm font-semibold mb-2">Routering</div>
          <div className="flex gap-2">
            <button onClick={() => setRoute({ ...route, auto: true })} className={`flex-1 rounded-xl border p-3 text-sm ${route.auto ? "border-pear-500 bg-pear-500/10" : "border-[var(--border)]"}`}>Auto (best passend)</button>
            <button onClick={() => setRoute({ ...route, auto: false })} className={`flex-1 rounded-xl border p-3 text-sm ${!route.auto ? "border-pear-500 bg-pear-500/10" : "border-[var(--border)]"}`}>Handmatig</button>
          </div>
        </div>

        {!route.auto && (
          <div className="grid grid-cols-2 gap-2">
            {models.map((m) => {
              const disabled = route.euOnly && !m.eu;
              return (
                <button key={m.key} disabled={disabled} onClick={() => setRoute({ ...route, model: m.key })}
                  className={`text-left rounded-xl border p-2.5 text-sm ${route.model === m.key ? "border-pear-500 bg-pear-500/10" : "border-[var(--border)]"} ${disabled ? "opacity-35 cursor-not-allowed" : ""}`}>
                  <div className="font-medium">{m.flag} {m.name}</div>
                  <div className="text-[10px] text-muted-fg">{m.eu ? "EU · AVG" : "tijdelijk uitgeschakeld (AVG)"} · {m.tags.join(", ")}</div>
                </button>
              );
            })}
          </div>
        )}
      </div>
    </div>
  </div>
);