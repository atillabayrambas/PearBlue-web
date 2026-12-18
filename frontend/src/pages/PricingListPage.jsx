import React, { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { Calculator, Globe, Server, ShieldCheck, ArrowRight, Info, Save, Share2, X, Check, Cloud, HardDrive, Mail, Layers, BadgePercent, ArrowUpRight } from "lucide-react";
import { toast } from "sonner";
import { useLang } from "../i18n/LanguageContext";
import { usePageSeo } from "../hooks/usePageSeo";
import { useBodyScrollLock } from "../hooks/useBodyScrollLock";
import { FALLBACK_CATEGORIES, loadPricingCatalog, priceLabel, smartAverage, effectiveUnitPrice, volumeDiscountFor, SERVICES } from "../data/pricing";
import { FeedbackWidget } from "../components/FeedbackWidget";

const SERVICE_ICON = { web: Globe, ict: Server, cyber: ShieldCheck };

const H1 = ({ children }) => <h1 className="font-heading text-4xl sm:text-5xl font-medium text-strong mb-4">{children}</h1>;
const H2 = ({ children }) => <h2 className="font-heading text-2xl sm:text-3xl font-semibold text-strong mt-12 mb-4">{children}</h2>;

// -----------------------------------------------------------------------------
// Hosting & Domeinen — recurring subscriptions for running a live site (domain,
// hosting & mail). Kept as its own section because it's a different product from
// the one-off project packages below. Prices are easy-to-edit constants so they
// can be tuned without touching markup.
// -----------------------------------------------------------------------------
const HOSTING_PLANS = [
  {
    key: "simple", icon: Cloud, accent: "pear",
    price: "€4,95", period: { nl: "/mnd", en: "/mo" }, alt: { nl: "€49/jaar", en: "€49/yr" },
    title: { nl: "Simple Hosting", en: "Simple Hosting" },
    tagline: { nl: "Snelle website op ons platform — klaar in een dag.", en: "Fast website on our platform — live within a day." },
    feats: {
      nl: ["React-/statische site op razendsnelle infra", "SSL, updates & basisbeveiliging inbegrepen", "Geschikt voor core/marketing sites"],
      en: ["React/static site on lightning-fast infra", "SSL, updates & base security included", "Great for core & marketing sites"],
    },
  },
  {
    key: "webhost", icon: HardDrive, accent: "blue",
    price: "€5,95", period: { nl: "/mnd", en: "/mo" },
    title: { nl: "Classic Webhosting", en: "Classic Webhosting" },
    tagline: { nl: "Eigen webruimte voor PHP & CMS (WordPress e.d.).", en: "Own webspace for PHP & CMS (WordPress and more)." },
    feats: {
      nl: ["PHP/CMS (WordPress e.d.)", "Meerdere sites op één pakket", "Eigen beheeromgeving"],
      en: ["PHP/CMS (WordPress and more)", "Multiple sites on one package", "Own management area"],
    },
  },
  {
    key: "mail", icon: Mail, accent: "violet",
    price: "€2,95", period: { nl: "/mnd", en: "/mo" },
    title: { nl: "Mail hosting", en: "Mail hosting" },
    tagline: { nl: "Mailboxen op je eigen domein (info@, jij@bedrijf).", en: "Mailboxes on your own domain (info@, you@company)." },
    feats: {
      nl: ["Incl. tot 5 mailboxen (webmail)", "IMAP/Outlook als optie (+€1/mnd)", "Spamfilter & aliassen inbegrepen"],
      en: ["Up to 5 mailboxes included (webmail)", "IMAP/Outlook optional (+€1/mo)", "Spam filter & aliases included"],
    },
  },
  {
    key: "domain", icon: Globe, accent: "amber", payable: false,
    price: "€6,95", period: { nl: "/jaar", en: "/yr" }, note: { nl: "vanaf", en: "from" },
    title: { nl: "Domeinen", en: "Domains" },
    tagline: { nl: "Alle TLD's — van .nl tot .com en .io.", en: "All TLDs — from .nl to .com and .io." },
    feats: {
      nl: [".nl, .com, .io en meer — alle TLD's", "DNS & beheer onder jouw account", "Registratie & verlenging in één hand"],
      en: [".nl, .com, .io and more — all TLDs", "DNS & management under your account", "Registration & renewal in one place"],
    },
  },
];

const HostingSection = ({ en }) => {
  const [checkout, setCheckout] = useState(null);
  const startCheckout = async (planKey, details = {}) => {
    const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
    try {
      const axios = (await import("axios")).default;
      const r = await axios.post(`${API}/hosting/checkout`, { plan_key: planKey, ...details });
      if (r.data?.checkout_url) window.location.href = r.data.checkout_url;
      else toast.error(en ? "Could not start checkout" : "Checkout starten mislukt");
    } catch (e) {
      toast.error(e?.response?.data?.detail || (en ? "Checkout failed" : "Checkout mislukt"));
    }
  };
  return (
  <section className="mt-12" data-testid="hosting-section">
    <p className="overline mb-2">{en ? "Hosting & domains · subscriptions" : "Hosting & domeinen · abonnementen"}</p>
    <H2>{en ? "Run your site — hosting, domain & mail" : "Draai je site — hosting, domein & e-mail"}</H2>
    <p className="text-muted-fg text-base max-w-2xl leading-relaxed">
      {en
        ? "A live site needs a domain, hosting and often mail. Pick one — or combine Simple Hosting + Mail and get a bundle discount."
        : "Een live site heeft een domein, hosting en vaak mail nodig. Kies er één — of combineer Simple Hosting + Mail en krijg bundelkorting."}
    </p>

    <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4" data-testid="hosting-cards">
      {HOSTING_PLANS.map((p) => {
        const Icon = p.icon;
        const accent = {
          pear: "bg-pear-500/10 text-pear-600 dark:text-pear-400",
          blue: "bg-sky-500/10 text-sky-600 dark:text-sky-400",
          violet: "bg-violet-500/10 text-violet-600 dark:text-violet-400",
          amber: "bg-amber-500/10 text-amber-600 dark:text-amber-400",
        }[p.accent];
        return (
          <div key={p.key} className="rounded-2xl border border-app surface p-5 flex flex-col" data-testid={`hosting-card-${p.key}`}>
            <div className={`inline-flex h-10 w-10 rounded-xl items-center justify-center ${accent}`}>
              <Icon className="h-5 w-5" />
            </div>
            <h3 className="mt-3 font-heading text-lg font-semibold text-strong">{en ? p.title.en : p.title.nl}</h3>
            <p className="mt-1 text-xs text-muted-fg leading-relaxed flex-1">{en ? p.tagline.en : p.tagline.nl}</p>
            <div className="mt-3 flex items-baseline gap-1">
              {p.note && <span className="text-[10px] uppercase tracking-widest text-muted-fg">{en ? p.note.en : p.note.nl}</span>}
              <span className="font-heading text-2xl font-semibold text-strong">{p.price}</span>
              <span className="text-xs text-muted-fg">{en ? p.period.en : p.period.nl}</span>
            </div>
            <ul className="mt-3 space-y-1.5 text-xs text-strong/90">
              {(en ? p.feats.en : p.feats.nl).map((f) => (
                <li key={f} className="flex items-start gap-1.5">
                  <Check className="h-3.5 w-3.5 text-pear-500 shrink-0 mt-0.5" /> {f}
                </li>
              ))}
            </ul>
            {p.payable !== false && (
              <button type="button" onClick={() => setCheckout({ key: p.key, title: en ? p.title.en : p.title.nl, price: p.price, period: en ? p.period.en : p.period.nl })} className="mt-3 inline-flex items-center gap-1.5 rounded-full bg-pear-600 text-white px-4 py-2 text-xs font-semibold hover:bg-pear-500 transition" data-testid={`hosting-buy-${p.key}`}>
                {en ? "Pay now" : "Betaal nu"} <ArrowUpRight className="h-3.5 w-3.5" />
              </button>
            )}
            {p.payable === false && (
              <Link to="/domeinen" className="mt-3 inline-flex items-center gap-1.5 rounded-full bg-amber-600 text-white px-4 py-2 text-xs font-semibold hover:bg-amber-500 transition" data-testid="hosting-choose-domain">
                {en ? "Choose your domain" : "Kies jouw domein"} <ArrowUpRight className="h-3.5 w-3.5" />
              </Link>
            )}
          </div>
        );
      })}
    </div>

    {/* Bundle callout */}
    <div className="mt-4 rounded-2xl border border-pear-300 bg-pear-50/60 dark:bg-pear-500/10 p-5 flex flex-wrap items-center justify-between gap-3" data-testid="hosting-bundle">
      <div className="flex items-center gap-3">
        <span className="inline-flex h-10 w-10 rounded-full items-center justify-center bg-pear-500 text-white">
          <BadgePercent className="h-5 w-5" />
        </span>
        <div>
          <p className="font-heading font-semibold text-strong">
            {en ? "Simple Hosting + Mail — 20% bundle discount" : "Simple Hosting + Mail — 20% bundelkorting"}
          </p>
          <p className="text-xs text-muted-fg">
            {en
              ? "Normally €4.95 + €3.95 = €8.90 → now only €6.95/mo"
              : "Normaal €4,95 + €3,95 = €8,90 → nu slechts €6,95/mnd"}
          </p>
        </div>
      </div>
      <Link to="/contact" className="btn-primary inline-flex items-center gap-1.5" data-testid="hosting-bundle-buy" onClick={() => setCheckout({ key: "bundle", title: en ? "Simple Hosting + Mail bundle" : "Simple Hosting + Mail bundel", price: "€6,95", period: en ? "/mo" : "/mnd" })}>
        {en ? "Get the bundle — pay" : "Pak de bundel — betaal"} <ArrowUpRight className="h-4 w-4" />
      </Link>
    </div>

    {checkout && (
      <HostingCheckoutModal
        plan={checkout}
        en={en}
        onClose={() => setCheckout(null)}
        onBuy={(details) => startCheckout(checkout.key, details)}
      />
    )}
  </section>
  );
};

function HostingCheckoutModal({ plan, en, onClose, onBuy }) {
  const [domain, setDomain] = useState("");
  const [purpose, setPurpose] = useState("");
  const [mailboxes, setMailboxes] = useState("");
  const [busy, setBusy] = useState(false);
  useBodyScrollLock(true);
  const needs = {
    domain: plan.key === "simple" || plan.key === "webhost" || plan.key === "bundle",
    purpose: plan.key === "simple" || plan.key === "webhost" || plan.key === "bundle",
    mailboxes: plan.key === "mail" || plan.key === "bundle",
  };
  const submit = async () => {
    if (!domain && !purpose && !mailboxes) {
      toast.error(en ? "Fill in at least one activation detail first" : "Vul eerst tenminste één activatiegegeven in");
      return;
    }
    setBusy(true);
    onBuy({ domain, purpose, mailboxes });
  };
  return (
    <div className="pb-modal" onClick={onClose} data-testid="hosting-checkout-modal">
      <div className="pb-modal-card w-full max-w-lg" onClick={(e) => e.stopPropagation()}>
        <header className="px-5 py-4 border-b border-app flex items-start justify-between gap-3 surface">
          <div>
            <h3 className="font-heading text-lg font-semibold text-strong">{en ? "Finish your order" : "Rond je bestelling af"}</h3>
            <p className="text-sm text-muted-fg">{plan.title} · {plan.price}{plan.period}</p>
          </div>
          <button onClick={onClose} className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-app text-muted-fg hover:text-strong" aria-label="Close">
            <X className="h-4 w-4" />
          </button>
        </header>
        <div className="p-5 space-y-4">
          <p className="text-xs text-muted-fg">
            {en
              ? "Activation happens right after payment. Tell us what to set up:"
              : "Na betaling activeren wij het. Vertel ons wat we moeten klaarzetten:"}
          </p>
          {needs.domain && (
            <label className="block">
              <span className="text-xs uppercase tracking-widest text-muted-fg block mb-1">{en ? "Domain or desired subdomain" : "Domeinnaam of gewenst subdomein"}</span>
              <input value={domain} onChange={(e) => setDomain(e.target.value)} className="mt-1 w-full rounded-lg border border-app px-3 py-2 text-sm" placeholder={en ? "e.g. yourcompany.nl" : "bijv. jouwbedrijf.nl"} data-testid="hosting-field-domain" />
            </label>
          )}
          {needs.purpose && (
            <label className="block">
              <span className="text-xs uppercase tracking-widest text-muted-fg block mb-1">{en ? "What goes live" : "Wat wil je live"}</span>
              <input value={purpose} onChange={(e) => setPurpose(e.target.value)} className="mt-1 w-full rounded-lg border border-app px-3 py-2 text-sm" placeholder={en ? "e.g. a website for my business" : "bijv. een website voor mijn bedrijf"} data-testid="hosting-field-purpose" />
            </label>
          )}
          {needs.mailboxes && (
            <label className="block">
              <span className="text-xs uppercase tracking-widest text-muted-fg block mb-1">{en ? "Mailbox addresses" : "Mailboxadressen"}</span>
              <input value={mailboxes} onChange={(e) => setMailboxes(e.target.value)} className="mt-1 w-full rounded-lg border border-app px-3 py-2 text-sm" placeholder="bijv. info@, admin@ jouwdomein" data-testid="hosting-field-mailboxes" />
            </label>
          )}
          <button type="button" onClick={submit} disabled={busy} className="btn-primary w-full inline-flex items-center justify-center" data-testid="hosting-checkout-confirm">
            {busy
              ? (en ? "Opening Stripe…" : "Stripe openen…")
              : `${en ? "Go to payment" : "Naar betaling"} — ${plan.price}${plan.period}`}
          </button>
          <p className="text-xs text-muted-fg">
            {en
              ? "Payments via Stripe (iDEAL/card). For domains the exact price depends on the TLD — we'll confirm by email."
              : "Betalingen via Stripe (iDEAL/card). Voor domeinen hangt de exacte prijs af van de TLD — we bevestigen per e-mail."}
          </p>
        </div>
      </div>
    </div>
  );
}

const PriceRow = ({ item, lang }) => (
  <tr className="border-b border-app/40 last:border-0" data-testid={`price-row-${item.id}`}>
    <td className="py-3 px-5 align-top text-strong">
      <div className="font-medium">{lang === "en" ? (item.en || item.nl) : item.nl}</div>
      {(item.note_nl || item.note_en) && (
        <div className="text-xs text-muted-fg mt-1">{lang === "en" ? (item.note_en || item.note_nl) : item.note_nl}</div>
      )}
    </td>
    <td className="py-3 px-5 text-right whitespace-nowrap text-pear-600 dark:text-pear-400 font-heading font-medium">
      {priceLabel(item, lang)}
    </td>
  </tr>
);

export default function PricingListPage() {
  const { lang } = useLang();
  const initialTab = (() => {
    if (typeof window === "undefined") return "web";
    const q = new URLSearchParams(window.location.search).get("tab");
    return ["web", "ict", "cyber"].includes(q) ? q : "web";
  })();
  const [activeService, setActiveService] = useState(initialTab);
  const [openCalc, setOpenCalc] = useState(false);
  const [catalog, setCatalog] = useState({ categories: FALLBACK_CATEGORIES, items: [] });
  usePageSeo({
    title: lang === "en" ? "Full pricelist — PearBlue" : "Volledige prijslijst — PearBlue",
    description: lang === "en"
      ? "Full pricelist for websites, ICT services and cybersecurity."
      : "Volledige prijslijst voor websites, ICT-diensten en cybersecurity.",
    path: "/prijslijst",
  });
  useEffect(() => {
    loadPricingCatalog().then(setCatalog);
  }, []);

  const serviceOfCat = useMemo(
    () => catalog.categories.reduce((m, c) => { m[c.key] = c.service; return m; }, {}),
    [catalog.categories]
  );
  const categoriesForActive = catalog.categories.filter((c) => c.service === activeService);
  const itemsByCat = (catKey) => catalog.items.filter((it) => it.cat === catKey);

  return (
    <div className="max-w-5xl mx-auto px-6 lg:px-10 py-16" data-testid="page-pricing-list">
      <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.45 }}>
        <p className="overline mb-3">{lang === "en" ? "Transparent pricing" : "Transparante prijzen"}</p>
        <H1>{lang === "en" ? "Full pricelist" : "Volledige prijslijst"}</H1>
        <p className="text-muted-fg text-lg max-w-2xl leading-relaxed">
          {lang === "en"
            ? "Every module is priced independently. Combine what you need — starting from as low as €200 for a fresh 5-page site."
            : "Elke module heeft een eigen prijs. Combineer wat je nodig hebt — vanaf €200 voor een frisse site van 5 pagina's."}
        </p>

        <HostingSection en={lang === "en"} />

        {window.location.search.includes("payment=succes") && (
          <div className="mt-4 rounded-2xl border border-emerald-300 bg-emerald-50/60 dark:bg-emerald-500/10 p-4 text-sm flex items-center gap-3" data-testid="hosting-paid-banner">
            <Check className="h-5 w-5 text-emerald-600 shrink-0" />
            <span>
              {lang === "en"
                ? "Payment received — we'll reach out to turn on your hosting."
                : "Betaling ontvangen — we nemen contact op om je hosting live te zetten."}
            </span>
          </div>
        )}

        <div className="mt-6 flex flex-wrap gap-3">
          <button onClick={() => setOpenCalc(true)} className="btn-primary" data-testid="pricing-open-calculator">
            <Calculator className="h-4 w-4" />
            {lang === "en" ? "Calculate your cost" : "Bereken jouw kosten"}
          </button>
          <Link to="/contact" className="btn-secondary" data-testid="pricing-cta-contact">
            {lang === "en" ? "Request a quote" : "Vraag een offerte"} <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        {/* 3 service tabs — Website / ICT / Cybersecurity */}
        <div className="mt-10 border-b border-app flex flex-wrap gap-1" data-testid="pricing-service-tabs">
          {SERVICES.map((s) => {
            const Icon = SERVICE_ICON[s.key];
            const active = activeService === s.key;
            return (
              <button
                key={s.key}
                onClick={() => setActiveService(s.key)}
                data-testid={`pricing-tab-${s.key}`}
                className={`inline-flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 -mb-px transition-colors ${
                  active ? "border-pear-500 text-pear-600" : "border-transparent text-muted-fg hover:text-strong"
                }`}
              >
                <Icon className="h-4 w-4" /> {lang === "en" ? s.en : s.nl}
              </button>
            );
          })}
        </div>

        {activeService === "web" && (
          <div className="mt-6 rounded-2xl border border-pear-200 bg-pear-50/40 dark:bg-pear-500/5 p-4 flex gap-3 items-start" data-testid="pricing-revisies-callout">
            <Info className="h-5 w-5 text-pear-500 shrink-0 mt-0.5" />
            <div className="text-sm text-strong/90">
              <strong>{lang === "en" ? "5 revisions included" : "5 revisies inbegrepen"}</strong> — {lang === "en"
                ? "the first 2 during test/design phase, the last 3 for refinements and final tweaks."
                : "de eerste 2 tijdens de test-/ontwerpfase, de laatste 3 voor verbeteringen en laatste aanpassingen."}
            </div>
          </div>
        )}

        {/* Category tables for the active service */}
        {categoriesForActive.map((c) => {
          const items = itemsByCat(c.key);
          if (!items.length) return null;
          return (
            <section key={c.key} id={`cat-${c.key}`} className="scroll-mt-24" data-testid={`pricing-cat-${c.key}`}>
              <H2>{lang === "en" ? c.en : c.nl}</H2>
              <div className="rounded-2xl border border-app overflow-hidden surface">
                <table className="w-full text-sm">
                  <tbody>
                    {items.map((it) => <PriceRow key={it.id} item={it} lang={lang} />)}
                  </tbody>
                </table>
              </div>
            </section>
          );
        })}

        {activeService === "ict" && (
          <div className="mt-6 rounded-2xl border border-pear-200 bg-pear-50/40 dark:bg-pear-500/5 p-4 flex gap-3 items-start" data-testid="pricing-ict-callout">
            <Info className="h-5 w-5 text-pear-500 shrink-0 mt-0.5" />
            <div className="text-sm text-strong/90">
              {lang === "en"
                ? "All ICT prices below exclude hardware unless noted. Complex projects may adjust after intake."
                : "Alle ICT-prijzen hieronder zijn excl. hardware tenzij aangegeven. Complexe projecten kunnen na intake worden bijgesteld."}
            </div>
          </div>
        )}

        <div className="mt-14 text-xs text-muted-fg">
          {lang === "en"
            ? "Prices are in EUR, excl. VAT (21%). Prices may be adapted per project after intake — see the calculator disclaimer."
            : "Prijzen zijn in EUR, excl. btw (21%). Prijzen kunnen na intake per project worden bijgesteld — zie de calculator-disclaimer."}
        </div>
      </motion.div>

      <FeedbackWidget page="prijslijst" />

      {openCalc && <CalculatorModal catalog={catalog} onClose={() => setOpenCalc(false)} />}
    </div>
  );
}

// -----------------------------------------------------------------------------
// Calculator — service-scoped tallies + combined total incl. BTW + Wishlist
// -----------------------------------------------------------------------------

const isRecurring = (u) => u === "per_maand" || u === "per_machine_maand";
const isHourly = (u) => u === "per_uur";
const VAT_RATE = 0.21;
const CALC_STORAGE = "pb_calc_wishlist";

const money = (n) => `€${(Math.round(n * 100) / 100).toLocaleString("nl-NL", { minimumFractionDigits: 0, maximumFractionDigits: 2 })}`;

function CalculatorModal({ catalog, onClose }) {
  const { lang } = useLang();
  const [tab, setTab] = useState("web");
  const [qty, setQty] = useState(() => {
    try { return JSON.parse(localStorage.getItem(CALC_STORAGE) || "{}"); } catch { return {}; }
  });
  const [customText, setCustomText] = useState(() => {
    try { return localStorage.getItem(`${CALC_STORAGE}_anders`) || ""; } catch { return ""; }
  });
  const setQ = (id, v) => setQty((p) => ({ ...p, [id]: v }));

  const { categories, items: PRICING } = catalog;
  const SERVICE_OF_CAT = useMemo(
    () => categories.reduce((m, c) => { m[c.key] = c.service; return m; }, {}),
    [categories]
  );
  const itemsByCat = (catKey) => PRICING.filter((it) => it.cat === catKey);

  const totals = useMemo(() => {
    const buckets = { web: { oneOff: 0, monthly: 0, hourly: 0 }, ict: { oneOff: 0, monthly: 0, hourly: 0 }, cyber: { oneOff: 0, monthly: 0, hourly: 0 } };
    const byCat = {}; // { catKey: { oneOff, monthly, hourly } }
    const chosen = []; // { id, label, qty, unit, price, cat }
    for (const item of PRICING) {
      if (item.tbd) continue;
      const q = qty[item.id] || 0;
      if (!q) continue;
      // Volume-discounted per-unit price (only cyber endpoint agent uses this today)
      const base = item.included ? 0 : effectiveUnitPrice(item, q);
      const line = base * q;
      const svc = SERVICE_OF_CAT[item.cat] || "web";
      if (!byCat[item.cat]) byCat[item.cat] = { oneOff: 0, monthly: 0, hourly: 0 };
      if (isRecurring(item.unit)) { buckets[svc].monthly += line; byCat[item.cat].monthly += line; }
      else if (isHourly(item.unit)) { buckets[svc].hourly += line; byCat[item.cat].hourly += line; }
      else { buckets[svc].oneOff += line; byCat[item.cat].oneOff += line; }
      chosen.push({ id: item.id, label: item.nl, qty: q, unit: item.unit, price: base, cat: item.cat, service: svc });
    }
    const activeSvcs = Object.entries(buckets).filter(([, b]) => b.oneOff || b.monthly || b.hourly);
    const combined = {
      oneOff: activeSvcs.reduce((s, [, b]) => s + b.oneOff, 0),
      monthly: activeSvcs.reduce((s, [, b]) => s + b.monthly, 0),
      hourly: activeSvcs.reduce((s, [, b]) => s + b.hourly, 0),
    };
    combined.subtotal = combined.oneOff;
    combined.btw = combined.oneOff * VAT_RATE;
    combined.grandTotal = combined.oneOff + combined.btw;
    combined.monthlyBtw = combined.monthly * VAT_RATE;
    combined.monthlyTotal = combined.monthly + combined.monthlyBtw;
    return { buckets, byCat, chosen, activeSvcs: activeSvcs.map(([k]) => k), combined };
  }, [qty, PRICING, SERVICE_OF_CAT]);

  const saveWishlist = () => {
    localStorage.setItem(CALC_STORAGE, JSON.stringify(qty));
    toast.success(lang === "en" ? "Saved to your device (wishlist)" : "Opgeslagen op je apparaat (wishlist)");
  };
  const clearWishlist = () => {
    setQty({});
    localStorage.removeItem(CALC_STORAGE);
    toast.info(lang === "en" ? "Wishlist cleared" : "Wishlist geleegd");
  };
  const shareLink = () => {
    const wishlistText = lang === "en"
      ? "This is my wishlist at PearBlue for my dream website, IT platform and security"
      : "Dit is mijn wishlist bij PearBlue voor mijn droom website, IT platform en de beveiliging";
    const lines = [
      wishlistText,
      "",
      `- ${lang === "en" ? "One-off" : "Eenmalig"}: ${money(totals.combined.oneOff)}`,
      `- ${lang === "en" ? "VAT 21%" : "BTW 21%"}: ${money(totals.combined.btw)}`,
      `- ${lang === "en" ? "Total incl. VAT" : "Totaal incl. btw"}: ${money(totals.combined.grandTotal)}`,
      totals.combined.monthly ? `- ${lang === "en" ? "Monthly" : "Per maand"}: ${money(totals.combined.monthly)} (${money(totals.combined.monthlyTotal)} incl. btw)` : "",
      totals.combined.hourly ? `- ${lang === "en" ? "Hourly" : "Uurlijks"}: ${money(totals.combined.hourly)}` : "",
      "",
      `${lang === "en" ? "Estimate URL: " : "Schatting URL: "}${window.location.origin}/prijslijst`,
    ].filter(Boolean).join("\n");
    if (navigator.share) {
      navigator.share({ title: "PearBlue — Wishlist", text: lines }).catch(() => {});
    } else {
      navigator.clipboard?.writeText(lines);
      toast.success(lang === "en" ? "Copied to clipboard" : "Gekopieerd naar klembord");
    }
  };

  const [openQuote, setOpenQuote] = useState(false);

  const tabCategories = categories.filter((c) => c.service === tab);

  // Lock body scroll while modal is open (also hides the floating chatbot on mobile)
  useBodyScrollLock(true);

  // Swipe-down-to-close (mobile). Track touch start Y on the header handle
  // and close if the user drags at least 80px downward within 400ms.
  const dragRef = useRef({ y: 0, t: 0 });
  const onDragStart = (e) => {
    const y = e.touches?.[0]?.clientY ?? 0;
    dragRef.current = { y, t: Date.now() };
  };
  const onDragEnd = (e) => {
    const y = e.changedTouches?.[0]?.clientY ?? 0;
    const dy = y - dragRef.current.y;
    const dt = Date.now() - dragRef.current.t;
    if (dy > 80 && dt < 500) onClose();
  };

  return (
    <div
      className="pb-modal"
      onClick={onClose}
      data-testid="pricing-calc-modal"
    >
      <div
        className="pb-modal-card w-full max-w-3xl"
        onClick={(e) => e.stopPropagation()}
      >
        <header
          className="px-4 sm:px-6 py-3 sm:py-4 border-b border-app flex items-start justify-between gap-3 surface shrink-0 relative"
          onTouchStart={onDragStart}
          onTouchEnd={onDragEnd}
          data-testid="pricing-calc-header"
        >
          {/* Swipe-down handle (mobile only) */}
          <div className="sm:hidden absolute top-1.5 left-1/2 -translate-x-1/2 w-10 h-1.5 rounded-full bg-slate-300/70 dark:bg-slate-600/70" aria-hidden="true" />
          <div className="min-w-0 flex-1 pt-2 sm:pt-0">
            <div className="font-heading text-lg sm:text-xl font-semibold text-strong flex items-center gap-2">
              <Calculator className="h-5 w-5 text-pear-500 shrink-0" />
              <span className="truncate">{lang === "en" ? "Cost calculator" : "Kostencalculator"}</span>
            </div>
            <p className="text-[11px] sm:text-xs text-muted-fg mt-0.5 line-clamp-2">
              {lang === "en"
                ? "Estimate only — final quote may differ based on scope and requirements."
                : "Slechts een schatting — de definitieve offerte kan afwijken op basis van scope en wensen."}
            </p>
          </div>
          <button
            onClick={onClose}
            className="shrink-0 rounded-full p-2 bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-strong active:scale-95 transition-transform"
            data-testid="pricing-calc-close"
            aria-label={lang === "en" ? "Close" : "Sluiten"}
          >
            <X className="h-5 w-5" />
          </button>
        </header>

        {/* Service tabs */}
        <div className="border-b border-app flex surface" data-testid="pricing-calc-service-tabs">
          {SERVICES.map((s) => {
            const Icon = SERVICE_ICON[s.key];
            return (
              <button
                key={s.key}
                onClick={() => setTab(s.key)}
                data-testid={`pricing-calc-tab-${s.key}`}
                className={`flex-1 px-4 py-3 text-sm font-medium border-b-2 -mb-px inline-flex items-center justify-center gap-2 ${
                  tab === s.key ? "border-pear-500 text-pear-600" : "border-transparent text-muted-fg hover:text-strong"
                }`}
              >
                <Icon className="h-4 w-4" /> {lang === "en" ? s.en : s.nl}
              </button>
            );
          })}
        </div>

        <div className="pb-modal-body px-6 py-4 space-y-6 surface">
          {tabCategories.length === 0 || tabCategories.every((c) => itemsByCat(c.key).every((i) => i.tbd)) ? (
            <div className="text-sm text-muted-fg text-center py-8">
              {lang === "en" ? "Prices for this service will be published soon. Contact us for a custom quote." : "Prijzen voor deze dienst worden binnenkort gepubliceerd. Neem contact op voor maatwerk."}
            </div>
          ) : tabCategories.map((c) => {
            const items = itemsByCat(c.key).filter((i) => !i.tbd && !i.included);
            if (!items.length) return null;
            const cb = totals.byCat[c.key];
            const hasCatTotal = cb && (cb.oneOff || cb.monthly || cb.hourly);
            return (
              <div key={c.key}>
                <h4 className="text-xs uppercase tracking-widest text-muted-fg mb-2">{lang === "en" ? c.en : c.nl}</h4>
                <ul className="space-y-2">
                  {items.map((it) => {
                    const supportsCount = ["per_stuk", "per_maand", "per_uur", "per_taal", "per_module", "per_20_items", "per_machine_maand"].includes(it.unit);
                    const cur = qty[it.id] || 0;
                    // Volume-discount preview for cyber endpoint agent
                    const hasVolume = Array.isArray(it.volume_tiers) && it.volume_tiers.length > 0;
                    const effPrice = hasVolume && cur > 0 ? effectiveUnitPrice(it, cur) : null;
                    const discount = hasVolume && cur > 0 ? volumeDiscountFor(it, cur) : 0;
                    return (
                      <li key={it.id} className="flex items-center justify-between gap-3 py-1.5">
                        <div className="min-w-0">
                          <div className="text-sm text-strong">{lang === "en" ? (it.en || it.nl) : it.nl}</div>
                          <div className="text-[11px] text-muted-fg">{priceLabel(it, lang)}</div>
                          {hasVolume && cur > 0 && discount > 0 && (
                            <div className="text-[10px] font-semibold text-emerald-600 dark:text-emerald-400 mt-0.5" data-testid={`pricing-calc-volume-${it.id}`}>
                              {lang === "en"
                                ? `Volume discount: −€${discount.toFixed(2)}/machine → €${effPrice.toFixed(2)}/mo × ${cur}`
                                : `Volumekorting: −€${discount.toFixed(2)}/machine → €${effPrice.toFixed(2)}/mnd × ${cur}`}
                            </div>
                          )}
                        </div>
                        {supportsCount ? (
                          <input
                            type="number"
                            min={0}
                            max={9999}
                            value={cur}
                            onChange={(e) => setQ(it.id, Math.max(0, parseInt(e.target.value || "0", 10)))}
                            className="w-24 rounded-lg border border-app bg-white dark:bg-slate-800 text-strong px-3 py-1.5 text-sm text-right"
                            data-testid={`pricing-calc-qty-${it.id}`}
                          />
                        ) : (
                          <label className="inline-flex items-center gap-2 cursor-pointer" data-testid={`pricing-calc-toggle-${it.id}`}>
                            <input
                              type="checkbox"
                              checked={cur > 0}
                              onChange={(e) => setQ(it.id, e.target.checked ? 1 : 0)}
                              className="accent-pear-500 h-4 w-4"
                            />
                            <span className="text-xs text-muted-fg">{lang === "en" ? "Include" : "Meenemen"}</span>
                          </label>
                        )}
                      </li>
                    );
                  })}
                </ul>
                {hasCatTotal && (
                  <div className="mt-2 flex flex-wrap items-center justify-end gap-3 text-[11px] rounded-lg bg-pear-50/60 dark:bg-pear-500/10 border border-pear-200/60 px-3 py-1.5" data-testid={`pricing-calc-cat-subtotal-${c.key}`}>
                    <span className="text-muted-fg uppercase tracking-widest text-[10px]">{lang === "en" ? "Subtotal" : "Subtotaal"}</span>
                    {cb.oneOff > 0 && <span className="text-strong font-mono">{lang === "en" ? "One-off" : "Eenmalig"}: <span className="text-pear-600 font-semibold">{money(cb.oneOff)}</span></span>}
                    {cb.monthly > 0 && <span className="text-strong font-mono">{lang === "en" ? "Monthly" : "Maandelijks"}: <span className="text-pear-600 font-semibold">{money(cb.monthly)}</span></span>}
                    {cb.hourly > 0 && <span className="text-strong font-mono">{lang === "en" ? "Hourly" : "Uurlijks"}: <span className="text-pear-600 font-semibold">{money(cb.hourly)}</span></span>}
                  </div>
                )}
              </div>
            );
          })}

          {/* "Anders" — free-text section for custom requests with info tooltip */}
          <div className="mt-4" data-testid="pricing-calc-anders">
            <div className="flex items-center gap-2 mb-2">
              <h4 className="text-xs uppercase tracking-widest text-muted-fg m-0">
                {lang === "en" ? "Other / custom request" : "Anders (op maat)"}
              </h4>
              <div className="relative group" data-testid="pricing-calc-anders-info-wrap">
                <span
                  className="inline-flex items-center justify-center w-4 h-4 rounded-full bg-pear-100 text-pear-700 text-[10px] font-bold cursor-help"
                  aria-label="info"
                  data-testid="pricing-calc-anders-info"
                >i</span>
                <div className="absolute left-6 top-1/2 -translate-y-1/2 w-72 rounded-lg bg-slate-900 text-white text-[11px] p-2.5 opacity-0 group-hover:opacity-100 pointer-events-none transition-opacity shadow-xl z-20">
                  {lang === "en"
                    ? "Describe any bespoke request here — this is not included in the price above because custom work is flexible. It usually increases the final quote depending on scope, complexity and delivery time."
                    : "Beschrijf hier je maatwerk-wensen — dit staat niet in de bovenstaande prijs omdat maatwerk flexibel is. De uiteindelijke offerte wordt meestal hoger, afhankelijk van omvang, complexiteit en levertijd."}
                </div>
              </div>
            </div>
            <textarea
              value={customText}
              onChange={(e) => { setCustomText(e.target.value); try { localStorage.setItem(`${CALC_STORAGE}_anders`, e.target.value); } catch { /* ignore */ } }}
              rows={3}
              maxLength={3000}
              placeholder={lang === "en"
                ? "e.g. integrate my existing accounting API, custom 3D hero animation, migration from Squarespace, multilingual TR/AR content, …"
                : "bijv. koppeling met mijn boekhoudingskoppeling, custom 3D hero-animatie, migratie vanaf Squarespace, meertalige TR/AR content, …"}
              className="w-full rounded-lg border border-app bg-white dark:bg-slate-800 text-strong px-3 py-2 text-sm resize-y"
              data-testid="pricing-calc-anders-text"
            />
          </div>
        </div>

        {/* Combined totals footer — compact 3-col grid on all screens so the list stays visible */}
        <footer className="border-t border-app px-3 sm:px-4 py-2.5 sm:py-3 bg-pear-50/50 dark:bg-slate-800 shrink-0">
          <div className="text-[10px] uppercase tracking-widest text-muted-fg mb-1.5">
            {lang === "en" ? `Combined (${totals.activeSvcs.length || 0}/3 services)` : `Gecombineerd (${totals.activeSvcs.length || 0}/3 diensten)`}
          </div>
          <div className="grid grid-cols-3 gap-1.5 sm:gap-2 text-[10px] sm:text-xs">
            <div className="rounded-lg border border-app bg-white/50 dark:bg-slate-900/50 p-1.5 sm:p-2.5" data-testid="pricing-calc-col-oneoff">
              <div className="text-[9px] sm:text-[10px] uppercase tracking-widest text-muted-fg mb-1">{lang === "en" ? "One-off" : "Eenmalig"}</div>
              <div className="flex justify-between gap-1"><span className="text-muted-fg hidden sm:inline">{lang === "en" ? "Subtotal" : "Subtotaal"}</span><span className="font-mono text-strong truncate" data-testid="pricing-calc-subtotal">{money(totals.combined.subtotal)}</span></div>
              <div className="flex justify-between gap-1"><span className="text-muted-fg hidden sm:inline">{lang === "en" ? "VAT 21%" : "BTW 21%"}</span><span className="font-mono text-strong truncate" data-testid="pricing-calc-vat">{money(totals.combined.btw)}</span></div>
              <div className="flex justify-between border-t border-app/50 mt-1 pt-1 font-semibold gap-1"><span className="text-strong hidden sm:inline">{lang === "en" ? "Total" : "Totaal"}</span><span className="font-mono text-pear-600 truncate" data-testid="pricing-calc-total-inclvat">{money(totals.combined.grandTotal)}</span></div>
            </div>
            <div className="rounded-lg border border-app bg-white/50 dark:bg-slate-900/50 p-1.5 sm:p-2.5" data-testid="pricing-calc-col-monthly">
              <div className="text-[9px] sm:text-[10px] uppercase tracking-widest text-muted-fg mb-1">{lang === "en" ? "Monthly" : "Maandelijks"}</div>
              <div className="flex justify-between gap-1"><span className="text-muted-fg hidden sm:inline">{lang === "en" ? "Subtotal" : "Subtotaal"}</span><span className="font-mono text-strong truncate">{money(totals.combined.monthly)}</span></div>
              <div className="flex justify-between gap-1"><span className="text-muted-fg hidden sm:inline">{lang === "en" ? "VAT 21%" : "BTW 21%"}</span><span className="font-mono text-strong truncate">{money(totals.combined.monthlyBtw)}</span></div>
              <div className="flex justify-between border-t border-app/50 mt-1 pt-1 font-semibold gap-1"><span className="text-strong hidden sm:inline">{lang === "en" ? "/mo" : "/m"}</span><span className="font-mono text-pear-600 truncate" data-testid="pricing-calc-monthly-total">{money(totals.combined.monthlyTotal)}</span></div>
            </div>
            <div className="rounded-lg border border-app bg-white/50 dark:bg-slate-900/50 p-1.5 sm:p-2.5" data-testid="pricing-calc-col-hourly">
              <div className="text-[9px] sm:text-[10px] uppercase tracking-widest text-muted-fg mb-1">{lang === "en" ? "Hourly" : "Uurlijks"}</div>
              <div className="flex justify-between gap-1"><span className="text-muted-fg hidden sm:inline">{lang === "en" ? "Subtotal" : "Subtotaal"}</span><span className="font-mono text-strong truncate">{money(totals.combined.hourly)}</span></div>
              <div className="flex justify-between gap-1"><span className="text-muted-fg hidden sm:inline">{lang === "en" ? "VAT 21%" : "BTW 21%"}</span><span className="font-mono text-strong truncate">{money(totals.combined.hourly * VAT_RATE)}</span></div>
              <div className="flex justify-between border-t border-app/50 mt-1 pt-1 font-semibold gap-1"><span className="text-strong hidden sm:inline">{lang === "en" ? "/hr" : "/uur"}</span><span className="font-mono text-pear-600 truncate" data-testid="pricing-calc-hourly-total">{money(totals.combined.hourly * (1 + VAT_RATE))}</span></div>
            </div>
          </div>
          <p className="mt-1.5 sm:mt-2 text-[9px] sm:text-[10px] text-muted-fg leading-tight hidden sm:block">
            {lang === "en"
              ? "Estimate only — final quote may differ. Setup is one-off, monthly costs recur, hourly rates are billed ad-hoc."
              : "Slechts een schatting — offerte kan afwijken. Setup is eenmalig, maandelijkse kosten zijn doorlopend, uurtarieven worden los gefactureerd."}
          </p>
          <div className="mt-2 flex flex-nowrap gap-1.5 justify-end overflow-x-auto [&::-webkit-scrollbar]:hidden [scrollbar-width:none]">
            <button type="button" onClick={clearWishlist} className="text-[11px] shrink-0 px-2.5 py-1 rounded-full border border-app hover:border-red-400 hover:text-red-500" data-testid="pricing-calc-clear">
              {lang === "en" ? "Clear" : "Leeg"}
            </button>
            <div className="relative inline-block group shrink-0" data-testid="pricing-calc-save-wrap">
              <button type="button" onClick={saveWishlist} className="text-[11px] px-2.5 py-1 rounded-full border border-app hover:border-pear-500 inline-flex items-center gap-1" data-testid="pricing-calc-save">
                <Save className="h-3 w-3" /> {lang === "en" ? "Save" : "Opslaan"}
              </button>
              <div className="absolute bottom-full right-0 mb-2 w-64 rounded-lg bg-slate-900 text-white text-[11px] p-2.5 opacity-0 group-hover:opacity-100 pointer-events-none transition-opacity shadow-xl z-10">
                {lang === "en"
                  ? "Saved locally in cookies/cache if you accepted cookies — otherwise only kept in this tab."
                  : "Opgeslagen in cookies/cache mits geaccepteerd — anders alleen in dit tabblad."}
              </div>
            </div>
            <button type="button" onClick={shareLink} className="text-[11px] shrink-0 px-2.5 py-1 rounded-full border border-app hover:border-pear-500 inline-flex items-center gap-1" data-testid="pricing-calc-share">
              <Share2 className="h-3 w-3" /> {lang === "en" ? "Share" : "Deel"}
            </button>
            <button
              type="button"
              onClick={() => setOpenQuote(true)}
              className="text-[11px] shrink-0 px-3 py-1 rounded-full bg-pear-500 text-white font-semibold hover:bg-pear-600 inline-flex items-center gap-1"
              data-testid="pricing-calc-request-quote"
            >
              {lang === "en" ? "Request quote" : "Offerte + wensen"}
              <ArrowRight className="h-3 w-3" />
            </button>
          </div>
          {/* Feedback widget inside modal (compact) */}
          <div className="pt-2 mt-2 border-t border-app/40">
            <FeedbackWidget page="calculator" className="!mt-0" />
          </div>
        </footer>
      </div>
      {openQuote && (
        <QuoteFromCalculator
          onClose={() => setOpenQuote(false)}
          totals={totals}
          lang={lang}
          customText={customText}
        />
      )}
    </div>
  );
}

// -----------------------------------------------------------------------------
// Quote form modal — pre-fills wishlist + adds a "Sfeer & verhaal" story field
// -----------------------------------------------------------------------------
function QuoteFromCalculator({ onClose, totals, lang, customText }) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [company, setCompany] = useState("");
  const [story, setStory] = useState("");
  const [busy, setBusy] = useState(false);

  const hasSelection = totals.chosen && totals.chosen.length > 0;

  const submit = async (e) => {
    e.preventDefault();
    if (!name || !email) {
      toast.error(lang === "en" ? "Fill in your name & email" : "Vul je naam en e-mail in");
      return;
    }
    setBusy(true);
    try {
      const payload = {
        name,
        email,
        company: company || undefined,
        language: lang,
        services: Array.from(new Set(totals.chosen.map((c) => c.service || "web"))),
        description: story || (lang === "en" ? "Quote request from calculator" : "Offerte-aanvraag via calculator"),
        story,
        custom_request: customText || undefined,
        wishlist_items: totals.chosen,
        wishlist_totals: {
          oneOff: Math.round(totals.combined.oneOff * 100) / 100,
          monthly: Math.round(totals.combined.monthly * 100) / 100,
          hourly: Math.round(totals.combined.hourly * 100) / 100,
          btw: Math.round(totals.combined.btw * 100) / 100,
          grandTotal: Math.round(totals.combined.grandTotal * 100) / 100,
        },
      };
      const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
      const axios = (await import("axios")).default;
      await axios.post(`${API}/quote`, payload);
      toast.success(lang === "en" ? "Quote request sent — we'll get back to you soon." : "Offerte-aanvraag verstuurd — we nemen snel contact op.");
      onClose();
    } catch (err) {
      toast.error(lang === "en" ? "Could not send — please try again." : "Verzenden mislukt — probeer opnieuw.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="pb-modal" style={{ zIndex: 80 }} onClick={onClose} data-testid="quote-from-calc-modal">
      <div
        className="pb-modal-card w-full max-w-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <header className="px-6 py-4 border-b border-app flex items-center justify-between shrink-0 surface">
          <div>
            <div className="font-heading text-lg font-semibold text-strong">
              {lang === "en" ? "Request quote & send calculation" : "Offerte + calculatie versturen"}
            </div>
            <p className="text-xs text-muted-fg mt-0.5">
              {lang === "en"
                ? "Your wishlist and totals are attached automatically."
                : "Je wishlist en totalen worden automatisch meegestuurd."}
            </p>
          </div>
          <button onClick={onClose} className="text-muted-fg hover:text-strong" data-testid="quote-from-calc-close"><X className="h-6 w-6" /></button>
        </header>
        <form onSubmit={submit} className="pb-modal-body p-6 space-y-4 surface">
          <div className="grid sm:grid-cols-2 gap-4">
            <label className="block">
              <span className="text-xs uppercase tracking-widest text-muted-fg">{lang === "en" ? "Name" : "Naam"} *</span>
              <input required value={name} onChange={(e) => setName(e.target.value)} className="mt-1 w-full rounded-lg border border-app px-3 py-2 text-sm" data-testid="quote-name" />
            </label>
            <label className="block">
              <span className="text-xs uppercase tracking-widest text-muted-fg">E-mail *</span>
              <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="mt-1 w-full rounded-lg border border-app px-3 py-2 text-sm" data-testid="quote-email" />
            </label>
          </div>
          <label className="block">
            <span className="text-xs uppercase tracking-widest text-muted-fg">{lang === "en" ? "Company" : "Bedrijf"}</span>
            <input value={company} onChange={(e) => setCompany(e.target.value)} className="mt-1 w-full rounded-lg border border-app px-3 py-2 text-sm" data-testid="quote-company" />
          </label>
          <label className="block">
            <span className="block text-xs uppercase tracking-widest text-muted-fg font-bold">
              {lang === "en" ? "MOOD & STORY OF YOUR WEBSITE" : "SFEER EN VERHAAL VAN UW WEBSITE"}
            </span>
            <span className="block text-[11px] text-muted-fg mt-0.5">
              {lang === "en"
                ? "What feeling should the site convey? What's the story behind your brand? Colours, references, examples you love — tell us anything."
                : "Wat voor gevoel moet de site uitstralen? Wat is het verhaal achter je merk? Kleuren, referenties, mooie voorbeelden — vertel het ons."}
            </span>
            <textarea
              value={story}
              onChange={(e) => setStory(e.target.value)}
              rows={5}
              maxLength={5000}
              placeholder={lang === "en"
                ? "e.g. Fresh, modern and playful — with a nod to nature. Similar to X or Y. Target audience: …"
                : "bijv. Fris, modern en speels — met een knipoog naar de natuur. Vergelijkbaar met X of Y. Doelgroep: …"}
              className="mt-1 w-full rounded-lg border border-app px-3 py-2 text-sm resize-y"
              data-testid="quote-story"
            />
          </label>
          {hasSelection && (
            <div className="rounded-lg border border-pear-200 bg-pear-50/40 dark:bg-pear-500/10 p-3 text-xs" data-testid="quote-wishlist-preview">
              <div className="font-heading font-semibold text-strong mb-1">{lang === "en" ? "Attached wishlist" : "Meegestuurde wishlist"}</div>
              <ul className="space-y-0.5 max-h-32 overflow-y-auto">
                {totals.chosen.slice(0, 20).map((c) => (
                  <li key={c.id} className="flex justify-between gap-2">
                    <span className="text-strong truncate">{c.label} × {c.qty}</span>
                    <span className="font-mono text-muted-fg">€{c.price * c.qty}</span>
                  </li>
                ))}
                {totals.chosen.length > 20 && <li className="text-muted-fg">+ {totals.chosen.length - 20} more…</li>}
              </ul>
              <div className="mt-2 pt-2 border-t border-pear-200/50 flex flex-wrap gap-3 justify-end text-[11px]">
                {totals.combined.oneOff > 0 && <span>{lang === "en" ? "One-off" : "Eenmalig"}: <b>{money(totals.combined.oneOff)}</b></span>}
                {totals.combined.monthly > 0 && <span>{lang === "en" ? "Monthly" : "Per maand"}: <b>{money(totals.combined.monthly)}</b></span>}
                {totals.combined.hourly > 0 && <span>{lang === "en" ? "Hourly" : "Per uur"}: <b>{money(totals.combined.hourly)}</b></span>}
              </div>
            </div>
          )}
          <div className="flex items-center justify-end gap-2 pt-2">
            <button type="button" onClick={onClose} className="text-xs px-4 py-2 rounded-full border border-app hover:border-slate-400" data-testid="quote-cancel">
              {lang === "en" ? "Cancel" : "Annuleren"}
            </button>
            <button type="submit" disabled={busy} className="btn-primary" data-testid="quote-submit">
              {busy
                ? (lang === "en" ? "Sending…" : "Bezig met versturen…")
                : (lang === "en" ? "Send request" : "Verstuur aanvraag")}
              <Check className="h-4 w-4" />
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
