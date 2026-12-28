import React, { useEffect, useRef, useState } from "react";
import { Bot, Send, X, Sparkles, RefreshCw, Paintbrush } from "lucide-react";
import { useLang } from "../i18n/LanguageContext";

const API = process.env.REACT_APP_PEARY_BASE || "https://login.pearblue.nl/api";
const TOKEN = process.env.REACT_APP_PEARY_SERVICE_TOKEN || "";
const LS_KEY = "peary_session_v1";
const LS_VISITOR = "pb_pearly_visitor";

// Stabiele bezoeker-id (per browser) — de backend gebruikt 'm voor de max.-5
// demo-edit-limiet (tijdelijke website-wijzigingen per unieke bezoeker).
function getVisitorId() {
  try {
    let id = localStorage.getItem(LS_VISITOR);
    if (!id) {
      id = (window.crypto && crypto.randomUUID ? crypto.randomUUID() : "v-" + Date.now() + "-" + Math.random().toString(36).slice(2, 10));
      localStorage.setItem(LS_VISITOR, id);
    }
    return id;
  } catch (_) { return ""; }
}

const GREETING = {
  nl: "Hoi! Ik ben **Pearly** 🍐 — de AI-assistent van PearBlue. Vraag me van alles over de website, hosting, domeinen of AI-diensten. Wil je een demo? Vraag me om **donker thema** of een **andere accentkleur** — dat pas ik direct (tijdelijk) toe!",
  en: "Hi! I'm **Pearly** 🍐 — the PearBlue AI assistant. Ask me anything about the website, hosting, domains or AI services. Want a demo? Ask me to switch to **dark mode** or change the **accent color** — I'll apply it live (temporarily)!",
};

export default function PearyWidget() {
  const { lang } = useLang();
  const en = lang === "en";
  const [open, setOpen] = useState(false);
  const [msgs, setMsgs] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [credits, setCredits] = useState(null);
  const [error, setError] = useState("");
  const [activeEdit, setActiveEdit] = useState(null);
  const [editsLeft, setEditsLeft] = useState(null);
  const bottomRef = useRef(null);

  // persist + load session (overleeft herladen)
  useEffect(() => {
    try {
      const raw = localStorage.getItem(LS_KEY);
      if (raw) setMsgs(JSON.parse(raw));
    } catch (_) {}
  }, []);
  useEffect(() => {
    try { localStorage.setItem(LS_KEY, JSON.stringify(msgs)); } catch (_) {}
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [msgs]);

  // credits-stand ophalen
  useEffect(() => {
    if (!TOKEN) return;
    fetch(`${API}/ai/credits`, { headers: { "x-pear-service-token": TOKEN } })
      .then((r) => r.json())
      .then((d) => { if (typeof d.balance === "number") setCredits(d.balance); })
      .catch(() => {});
  }, []);

  // --- tijdelijke stylingswijziging (alleen in de huidige sessie; verloren bij verversen) ---
  const applyEdit = (edit) => {
    setActiveEdit(edit || null);
    const old = document.getElementById("pearly-edit");
    if (old) old.remove();
    const rules = [];
    if (edit?.accent) {
      const a = edit.accent;
      rules.push(
        `.bg-pear-500,.bg-pear-600,.bg-pear-700,.hover\\:bg-pear-600:hover{background-color:${a}!important}`,
        `.text-pear-500,.text-pear-600,.hover\\:text-pear-600:hover{color:${a}!important}`,
        `.border-pear-500,.border-pear-200,.border-pear-300,.focus\\:border-pear-500:focus{border-color:${a}!important}`,
        `.from-pear-500{--tw-gradient-from:${a}!important}.to-pear-300{--tw-gradient-to:${a}!important}`,
        `.pear-blob{background:${a}!important}`,
        `.ring-pear-500\\/40{--tw-ring-color:${a}!important}`
      );
    }
    if (edit?.hide_logo) rules.push('[data-testid="brand-logo"]{display:none!important}');
    if (rules.length) {
      const el = document.createElement("style");
      el.id = "pearly-edit";
      el.textContent = rules.join(" ");
      document.head.appendChild(el);
    }
    if (edit?.mode === "dark") document.documentElement.classList.add("dark");
    if (edit?.mode === "light") document.documentElement.classList.remove("dark");
  };
  const resetEdit = () => {
    document.getElementById("pearly-edit")?.remove();
    let stored = null; try { stored = localStorage.getItem("pb_theme_mode"); } catch (_) {}
    const sysDark = !!window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    const wantDark = stored === "dark" || ((stored === "system" || !stored) && sysDark);
    document.documentElement.classList.toggle("dark", wantDark);
    setActiveEdit(null);
  };

  const send = async () => {
    const text = input.trim();
    if (!text || busy) return;
    setError("");
    const userMsg = { role: "user", content: text };
    const next = [...msgs, userMsg];
    setMsgs(next);
    setInput("");
    setBusy(true);
    // typing bubble
    setMsgs((m) => [...m, { role: "assistant", content: "", typing: true }]);
    try {
      const history = next
        .filter((m) => m.role !== "system" && !m.typing && m.content)
        .slice(-12)
        .map((m) => ({ role: m.role, content: m.content }));
      const ctrl = new AbortController();
      // Backend (gratis-modellenketen + fallback) is variabel traag (10s-60s+):
      // ruim de tijd geven en nooit een rauwe browser-fout tonen.
      const to = setTimeout(() => ctrl.abort(), 150000);
      try {
        const res = await fetch(`${API}/peary/chat`, {
          method: "POST",
          headers: { "Content-Type": "application/json", "x-pear-service-token": TOKEN },
          body: JSON.stringify({ message: text, history, visitor_id: getVisitorId() }),
          signal: ctrl.signal,
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
        if (typeof data.credits_left === "number") setCredits(data.credits_left);
        if (typeof data.edits_left === "number") setEditsLeft(data.edits_left);
        if (data.edit) applyEdit(data.edit);
        setMsgs((m) => {
          const copy = m.slice();
          copy.pop();
          copy.push({ role: "assistant", content: data.answer });
          if (data.escalated) {
            copy.push({ role: "system", content: en
              ? "↩️ Doorgezet naar een medewerker van PearBlue."
              : "↩️ Doorgezet naar een medewerker van PearBlue." });
          }
          return copy;
        });
      } finally {
        clearTimeout(to);
      }
    } catch (e) {
      setMsgs((m) => m.slice(0, -1)); // typende bubbel weg
      setError(
        e && e.name === "AbortError"
          ? (en ? "Pearly is still thinking — free models can be a bit slow right now. Give it a moment and try again." : "Pearly denkt nog na — de gratis modellen kunnen soms even duren. Probeer het over een moment opnieuw.")
          : (e.message || "Er ging iets mis.")
      );
    } finally {
      setBusy(false);
    }
  };

  const fmt = (raw) => {
    if (!raw) return "";
    // minimale markdown: **vet** en nieuwe regels
    const esc = raw.split("\n").filter(Boolean).join("\n");
    const bolded = esc.split(/\*\*(.+?)\*\*/).map((p, i) =>
      i % 2 === 1 ? <strong key={i}>{p}</strong> : <span key={i}>{p}</span>
    );
    return bolded;
  };

  return (
    <>
      {activeEdit && (
        <div className="fixed bottom-24 right-5 z-[72] flex items-center gap-2 rounded-full border border-app bg-surface px-3 py-2 text-xs shadow-xl dark:bg-surface">
          <Paintbrush className="h-3.5 w-3.5 text-pear-500" />
          <span className="text-strong">{en ? "Pearly styled this (temporary)" : "Pearly aangepast (tijdelijk)"}</span>
          <button onClick={resetEdit} className="ml-1 text-pear-500 font-semibold hover:underline">{en ? "Reset" : "Reset"}</button>
          <button onClick={resetEdit} aria-label="close" className="text-muted-fg hover:text-strong"><X className="h-3.5 w-3.5" /></button>
        </div>
      )}

      {/* Knop rechtsonder */}
      <button
        onClick={() => setOpen((o) => !o)}
        aria-label={en ? "Chat with Pearly" : "Chat met Pearly"}
        className="fixed bottom-5 right-5 z-[70] flex h-14 w-14 items-center justify-center rounded-full text-white shadow-xl hover:scale-105 transition-transform"
        style={{ background: "linear-gradient(135deg,#16a34a,#059669 45%,#0ea5e9)" }}
      >
        {open ? <X className="h-6 w-6" /> : (
          <span className="relative flex items-center justify-center">
            <Bot className="h-7 w-7" />
            <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-amber-400 text-[9px] text-emerald-950">
              🍐
            </span>
          </span>
        )}
      </button>

      {/* Paneel */}
      {open && (
        <div className="fixed bottom-24 right-5 z-[70] flex w-[min(380px,calc(100vw-2.5rem))] flex-col overflow-hidden rounded-2xl border border-app bg-surface shadow-2xl"
          style={{ maxHeight: "min(520px, 70vh)" }}>
          <div className="flex items-center gap-2.5 bg-gradient-to-r from-emerald-600 to-teal-600 px-4 py-3 text-white">
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-white/15">
              <Sparkles className="h-5 w-5" />
            </span>
            <div className="min-w-0 flex-1">
              <p className="font-heading font-semibold leading-tight">
                Pearly <span className="text-[10px] align-middle">🍐</span>
              </p>
              <p className="text-[11px] text-white/75 leading-tight">
                {en ? "PearBlue AI, powered by Pear Credits" : "PearBlue AI, aangedreven door Pear Credits"}
              </p>
            </div>
            {typeof credits === "number" && (
              <span className="rounded-full bg-white/15 px-2 py-0.5 text-[11px] font-medium">
                {credits} {en ? "cr" : "cr"}
              </span>
            )}
          </div>

          {editsLeft === 0 && (
            <div className="border-b border-emerald-700/40 bg-emerald-900/25 px-3 py-2 text-[11px] leading-snug text-emerald-50">
              {en ? (
                <>Free demo-edits used (5/5). I still answer questions &amp; give advice here. Want Pearly on <em>your</em> website? <a href="/contact" className="font-semibold underline">Ask PearBlue</a>.</>
              ) : (
                <>Gratis demo-wijzigingen opgebruikt (5/5). Ik beantwoord hier nog vragen &amp; geef advies. Pearly op <em>jouw</em> website? <a href="/contact" className="font-semibold underline">Vraag PearBlue</a>.</>
              )}
            </div>
          )}

          <div className="flex-1 space-y-2.5 overflow-y-auto bg-muted px-3 py-3" style={{ maxHeight: 340 }}>
            {msgs.length === 0 && (
              <Bubble role="assistant" noType>{fmt(en ? GREETING.en : GREETING.nl)}</Bubble>
            )}
            {msgs.map((m, i) => (
              <Bubble key={i} role={m.role} typing={m.typing}>
                {m.typing ? <Typing /> : fmt(m.content)}
              </Bubble>
            ))}
            <div ref={bottomRef} />
          </div>

          {error && <p className="px-3 pt-1 text-xs text-red-500">{error}</p>}

          <div className="flex items-end gap-2 border-t border-app bg-surface p-3">
            <textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }}
              rows={1}
              placeholder={en ? "Ask Pearly a question…" : "Stel Pearly een vraag…"}
              className="max-h-28 flex-1 resize-none rounded-lg border border-app bg-muted px-3 py-2 text-sm text-strong placeholder:text-muted-fg outline-none"
            />
            <button
              onClick={send}
              disabled={busy || !input.trim()}
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-emerald-600 text-white disabled:opacity-40"
            >
              {busy ? <RefreshCw className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
            </button>
          </div>
        </div>
      )}
    </>
  );
}

function Bubble({ role, children, typing }) {
  const mine = role === "user";
  if (role === "system") {
    return (
      <p className="mx-auto max-w-[90%] text-center text-[11px] italic text-muted-fg">{children}</p>
    );
  }
  return (
    <div className={`flex ${mine ? "justify-end" : "justify-start"}`}>
      <div className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-3 py-2 text-sm leading-snug ${
        mine
          ? "bg-emerald-600 text-white"
          : typing
            ? "bg-surface text-muted-fg"
            : "border border-app bg-surface text-strong"
      }`}>
        {children}
      </div>
    </div>
  );
}

function Typing() {
  return <span className="flex gap-1 py-1"><span className="h-1.5 w-1.5 animate-bounce rounded-full bg-emerald-500" /><span className="h-1.5 w-1.5 animate-bounce rounded-full bg-emerald-500" style={{ animationDelay: "0.1s" }} /><span className="h-1.5 w-1.5 animate-bounce rounded-full bg-emerald-500" style={{ animationDelay: "0.2s" }} /></span>;
}