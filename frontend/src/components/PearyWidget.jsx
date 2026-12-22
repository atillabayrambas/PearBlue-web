import React, { useEffect, useRef, useState } from "react";
import { Bot, Send, X, Sparkles, RefreshCw } from "lucide-react";
import { useLang } from "../i18n/LanguageContext";

const API = process.env.REACT_APP_PEARY_BASE || "https://login.pearblue.nl/api";
const TOKEN = process.env.REACT_APP_PEARY_SERVICE_TOKEN || "";
const LS_KEY = "peary_session_v1";

const GREETING = {
  nl: "Hoi! Ik ben **Peary** 🍐 — je PearBlue-assistent. Stel je vraag over de website, hosting, domeinen of AI-diensten.",
  en: "Hi! I'm **Peary** 🍐 — your PearBlue assistant. Ask me anything about the website, hosting, domains or AI services.",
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
  const bottomRef = useRef(null);

  const adminToken = typeof window !== "undefined" ? localStorage.getItem("pb_admin_token") : null;
  const [authed] = useState(() => !!adminToken);

  // Alleen beheerders hebben toegang tot Peary
  if (!authed) return null;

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
  const authHeaders = { "Authorization": `Bearer ${adminToken}`, "x-pear-service-token": TOKEN };
  useEffect(() => {
    if (!TOKEN || !authed) return;
    fetch(`${API}/ai/credits`, { headers: authHeaders })
      .then((r) => r.json())
      .then((d) => { if (typeof d.balance === "number") setCredits(d.balance); })
      .catch(() => {});
  }, []);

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
      const res = await fetch(`${API}/peary/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders },
        body: JSON.stringify({ message: text, history }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
      if (typeof data.credits_left === "number") setCredits(data.credits_left);
      setMsgs((m) => {
        const copy = m.slice();
        copy.pop(); // typende bubbel weg
        copy.push({ role: "assistant", content: data.answer });
        if (data.escalated) {
          copy.push({
            role: "system",
            content: en
              ? "↩️ Dit is doorgestuurd naar onze mens van dienst. Je hebt 90% van de gebruikte credits teruggekregen."
              : "↩️ Dit is doorgestuurd naar onze mens van dienst. Je hebt 90% van de gebruikte credits teruggekregen.",
          });
        }
        return copy;
      });
    } catch (e) {
      setMsgs((m) => m.slice(0, -1)); // typende bubbel weg
      setError(e.message || en ? "Er ging iets mis." : "Er ging iets mis.");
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
      {/* Knop rechtsonder */}
      <button
        onClick={() => setOpen((o) => !o)}
        aria-label={en ? "Chat with Peary" : "Chat met Peary"}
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
                Peary <span className="text-[10px] align-middle">🍐</span>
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
              placeholder={en ? "Ask Peary a question…" : "Stel Peary een vraag…"}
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