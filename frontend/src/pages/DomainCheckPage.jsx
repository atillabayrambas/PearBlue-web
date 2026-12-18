import React, { useState } from "react";
import { useLang } from "../i18n/LanguageContext";
import { toast } from "sonner";
import { Search, Check, X, ArrowUpRight, Globe, Sparkles } from "lucide-react";
import { useBodyScrollLock } from "../hooks/useBodyScrollLock";
import { usePageSeo } from "../hooks/usePageSeo";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const TERMS = [1, 2, 5];

export default function DomainCheckPage() {
  const { lang } = useLang();
  const en = lang === "en";
  const [query, setQuery] = useState("");
  const [searching, setSearching] = useState(false);
  const [results, setResults] = useState(null);
  const [order, setOrder] = useState(null); // { domain, tld, priceYearCents }
  const [times, setTimes] = useState(1);
  const [paid, setPaid] = useState(window.location.search.includes("payment=succes"));

  usePageSeo({ title: en ? "Find your domain — PearBlue" : "Vind jouw domein — PearBlue", path: "/domeinen" });

  const check = async () => {
    const name = query.trim();
    if (name.length < 2) return toast.error(en ? "Type a domain name first" : "Typ eerst een domeinnaam");
    setSearching(true);
    try {
      const axios = (await import("axios")).default;
      const r = await axios.post(`${API}/domains/check`, { name });
      setResults(r.data.results);
    } catch (e) {
      toast.error(e?.response?.data?.detail || (en ? "Check failed" : "Controle mislukt"));
    } finally {
      setSearching(false);
    }
  };

  const must = (cen) => (cen / 100).toFixed(2).replace(".", ",");
  const startOrder = async (method) => {
    const tld = order.domain.split(".").pop();
    try {
      const axios = (await import("axios")).default;
      const url = method === "monthly" ? `${API}/domains/subscribe` : `${API}/domains/checkout`;
      const payload = method === "monthly"
        ? { domain: order.domain, tld }
        : { domain: order.domain, tld, years: times };
      const r = await axios.post(url, payload);
      if (r.data?.checkout_url) window.location.href = r.data.checkout_url;
      else toast.error(en ? "Could not start checkout" : "Checkout starten mislukt");
    } catch (e) {
      toast.error(e?.response?.data?.detail || (en ? "Checkout failed" : "Checkout mislukt"));
    }
  };

  const rows = results || [];

  return (
    <div className="max-w-3xl mx-auto px-4 sm:px-6 pb-16">
      <p className="overline mb-2">{en ? "Domains · registration" : "Domeinen · registratie"}</p>
      <h1 className="font-heading text-3xl sm:text-4xl font-semibold text-strong">{en ? "Find your domain" : "Vind jouw domein"}</h1>
      <p className="text-muted-fg text-base mt-2 max-w-2xl">
        {en
          ? "Type a name and see in real time which extensions are still free. Order and we register it for you."
          : "Typ een naam en zie live welke extensies nog vrij zijn. Bestel en wij registreren 'm voor je."}
      </p>

      <div className="mt-6 flex items-stretch gap-3">
        <div className="relative">
          <Search className="absolute left-3 top-3 h-4 w-4 text-muted-fg" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={en ? "yourbusiness" : "jouwbedrijf"}
            className="w-64 rounded-full border border-app px-10 py-2.5 text-sm"
            data-testid="domain-search-input"
          />
        </div>
        <button onClick={check} disabled={searching} className="btn-primary inline-flex items-center gap-1.5" data-testid="domain-check-btn">
          {searching ? (en ? "Checking…" : "Controleren…") : (en ? "Check availability" : "Check beschikbaarheid")}
          <Sparkles className="h-4 w-4" />
        </button>
      </div>

      {paid && (
        <div className="mt-5 rounded-2xl border border-emerald-300 bg-emerald-50/60 dark:bg-emerald-500/10 p-4 text-sm flex items-center gap-3" data-testid="domain-paid-banner">
          <Check className="h-5 w-5 text-emerald-600 shrink-0" />
          <span>{en ? "Payment received — we'll register your domain and confirm by email." : "Betaling ontvangen — we registreren je domein en bevestigen per e-mail."}</span>
        </div>
      )}

      {rows.length > 0 && (
        <div className="mt-8">
          <h2 className="font-heading text-lg font-semibold text-strong mb-3">
            {en ? `Availability for “${query}”` : `Beschikbaarheid voor “${query}”`}
          </h2>
          <ul className="grid gap-3" data-testid="domain-results">
            {rows.map((r) => (
              <li key={r.tld} className="rounded-2xl border border-app surface p-4 flex flex-wrap items-center justify-between gap-3" data-testid={`domain-result-${r.tld}`}>
                <div className="flex items-center gap-3">
                  <Globe className="h-5 w-5 text-strong" />
                  <div>
                    <p className="font-heading text-base font-semibold text-strong">{r.domain}</p>
                    <p className="text-xs text-muted-fg">{en ? "per year" : "per jaar"} · €{must(r.price_year_cents)}</p>
                  </div>
                </div>
                {r.available ? (
                  <button
                    type="button"
                    onClick={() => setOrder({ domain: r.domain, priceYearCents: r.price_year_cents })}
                    className="rounded-full bg-pear-600 text-white px-4 py-2 text-xs font-semibold hover:bg-pear-500 transition inline-flex items-center gap-1.5"
                    data-testid={`domain-buy-${r.tld}`}
                  >
                    {en ? "Register" : "Registreer"} <ArrowUpRight className="h-3.5 w-3.5" />
                  </button>
                ) : (
                  <span className="text-xs font-semibold text-red-500 uppercase tracking-widest">{en ? "Taken" : "Bezet"}</span>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}

      {order && (
        <DomainOrderModal
          domain={order.domain}
          priceYearCents={order.priceYearCents}
          terms={TERMS}
          onClose={() => setOrder(null)}
          onStart={startOrder}
          en={en}
        />
      )}
    </div>
  );
}

function DomainOrderModal({ domain, priceYearCents, terms, onClose, onStart, en }) {
  const [years, setYears] = useState(1);
  const [method, setMethod] = useState("direct"); // direct | monthly
  useBodyScrollLock(true);
  const must = (cen) => (cen / 100).toFixed(2).replace(".", ",");
  const monthly = Math.max(50, Math.round(priceYearCents / 12));
  const total = priceYearCents * years;
  const tld = domain.split(".").pop().toUpperCase();
  return (
    <div className="pb-modal" onClick={onClose} data-testid="domain-order-modal">
      <div className="pb-modal-card w-full max-w-lg" onClick={(e) => e.stopPropagation()}>
        <header className="px-5 py-4 border-b border-app flex items-start justify-between gap-3 surface">
          <div>
            <h3 className="font-heading text-lg font-semibold text-strong">{en ? "Register your domain" : "Registreer je domein"}</h3>
            <p className="text-sm text-muted-fg">{domain}</p>
          </div>
          <button onClick={onClose} className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-app text-muted-fg hover:text-strong" aria-label="Close">
            <X className="h-4 w-4" />
          </button>
        </header>
        <div className="p-5 space-y-4">
          <label className="block">
            <span className="text-xs uppercase tracking-widest text-muted-fg block mb-2">{en ? "Registration term" : "Registratietermijn"}</span>
            <div className="flex flex-wrap gap-2">
              {terms.map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => setYears(t)}
                  className={`inline-flex items-center gap-1 rounded-full px-4 py-2 text-xs font-semibold transition ${years === t ? "bg-pear-600 text-white" : "border border-app text-strong"}`}
                  data-testid={`domain-term-${t}`}
                >
                  {t === 1 ? (en ? "1 year" : "1 jaar") : `${t} ${en ? "years" : "jaar"}`}
                  <span className="text-muted-fg"> · €{must(priceYearCents * t)}</span>
                </button>
              ))}
            </div>
          </label>
          <label className="block">
            <span className="text-xs uppercase tracking-widest text-muted-fg block mb-2">{en ? "Payment" : "Betaling"}</span>
            <div className="flex flex-wrap gap-2">
              <button type="button" onClick={() => setMethod("direct")} className={`inline-flex items-center gap-1 rounded-full px-4 py-2 text-xs font-semibold transition ${method === "direct" ? "bg-pear-600 text-white" : "border border-app text-strong"}`} data-testid="domain-method-direct">
                {en ? "Pay now (one-off)" : "Direct betalen (eenmalig)"}
              </button>
              <button type="button" onClick={() => setMethod("monthly")} className={`inline-flex items-center gap-1 rounded-full px-4 py-2 text-xs font-semibold transition ${method === "monthly" ? "bg-pear-600 text-white" : "border border-app text-strong"}`} data-testid="domain-method-monthly">
                {en ? "Monthly direct debit" : "Maandelijkse incasso"} · €{must(monthly)}/mnd
              </button>
            </div>
          </label>
          <div className="rounded-xl border border-app px-4 py-3 flex items-center justify-between gap-3">
            <span className="text-xs uppercase tracking-widest text-muted-fg">{method === "monthly" ? (en ? "Monthly (recurring)" : "Maandelijks (doorlopend)") : (en ? "Total (incl. VAT)" : "Totaal (incl. btw)")}</span>
            <span className="font-heading text-lg font-semibold text-strong">€{must(method === "monthly" ? monthly : total)} {method === "monthly" ? (en ? "/mo" : "/mnd") : `/ ${years === 1 ? "jaar" : years + " jaar"}`}</span>
          </div>
          <button type="button" onClick={() => onStart(method)} className="btn-primary w-full inline-flex items-center justify-center" data-testid="domain-checkout-confirm">
            {method === "monthly"
              ? (en ? "Authorise & start monthly" : "Machtiging & maandincasso")
              : `${en ? "Go to payment" : "Naar betaling"} — €${must(total)}`}
            <ArrowUpRight className="h-4 w-4" />
          </button>
          <p className="text-xs text-muted-fg">
            {en
              ? `Payment via Stripe (iDEAL/card). Registration for .${tld} is executed shortly after payment and confirmed by email.`
              : `Betaling via Stripe (iDEAL/card). Registratie voor .${tld} wordt kort na betaling uitgevoerd en per e-mail bevestigd.`}
          </p>
        </div>
      </div>
    </div>
  );
}