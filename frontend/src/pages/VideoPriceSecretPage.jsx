import React from "react";
import { Link } from "react-router-dom";
import { Camera, Video, Mic, Film, Sparkles, Check } from "lucide-react";
import { useLang } from "../i18n/LanguageContext";
import { usePageSeo } from "../hooks/usePageSeo";

// Unlisted client-shareable pricelist. NOT in any navigation. Access via a
// secret token in the URL (the user shares the full link privately). Noindex
// so it never appears in search engines.
const SECRET_KEY = "vb-8f3c9d2a-7e41-4f5b";
const SECRET_PARAM = "key";

const SECTIONS = [
  {
    icon: Camera, accent: "text-amber-500", title: { nl: "Fotografie", en: "Photography" },
    items: [
      { nl: "Bedrijfsportret / profielfoto (locatie)", en: "Business portrait (on site)", price: "€95" },
      { nl: "Bedrijfsreportage (tot 2 uur, incl. bewerking)", en: "Business reportage (up to 2h incl. edits)", price: "€250" },
      { nl: "Product- / interieurfotografie set", en: "Product / interior set", price: "€180" },
      { nl: "Extra uur fotografie", en: "Extra hour", price: "€75" },
    ],
  },
  {
    icon: Video, accent: "text-sky-500", title: { nl: "Videoproductie", en: "Video production" },
    items: [
      { nl: "Promofilm 30–60 sec (full-service)", en: "Promo film 30–60s (full-service)", price: "€450" },
      { nl: "Bedrijfsfilm / interview (tot 3 min)", en: "Corporate film / interview (up to 3 min)", price: "€750" },
      { nl: "Reels / verticale social clips (per stuk)", en: "Reels / vertical clips (each)", price: "€120" },
      { nl: "Videograf dagdeel (4 uur, incl. wizard)", en: "Videographer half day (4h, incl. drone)", price: "€550" },
    ],
  },
  {
    icon: Mic, accent: "text-violet-500", title: { nl: "Podcast & Audio", en: "Podcast & Audio" },
    items: [
      { nl: "Podcast-opname + montage (60 min)", en: "Podcast recording + edit (60 min)", price: "€280" },
      { nl: "Audioreclame / voice-over (in studio)", en: "Audio ad / voice-over (studio)", price: "€95" },
      { nl: "Podium/event registratie (dagdeel)", en: "Event recording (half day)", price: "€480" },
    ],
  },
  {
    icon: Film, accent: "text-emerald-500", title: { nl: "Extra's & eindproduct", en: "Extras & deliverables" },
    items: [
      { nl: "Kleurcorrectie / grading", en: "Colour grading", price: "€40/uu" },
      { nl: "Snelle levering (binnen 48u)", en: "Express delivery (48h)", price: "+60%" },
      { nl: "Alle ruwe beelden (RAW/full-res)", en: "All raw footage (RAW/full-res)", price: "€75" },
    ],
  },
];

export default function VideoPriceSecretPage() {
  const { lang } = useLang();
  const en = lang === "en";
  const key = new URLSearchParams(window.location.search).get(SECRET_PARAM);
  usePageSeo({ title: en ? "Video & Fotografie — pricelist" : "Video & Fotografie — prijslijst", path: "/video-prijslijst", noindex: true });

  if (key !== SECRET_KEY) {
    // Secret page — no key = quietly go home (don't reveal it exists).
    return <RedirectHome en={en} />;
  }

  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 pb-16">
      <div className="flex flex-wrap items-center gap-2 pt-8">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-pear-300 bg-pear-50/60 dark:bg-pear-500/10 px-3 py-1 text-[11px] uppercase tracking-widest text-strong">
          <Sparkles className="h-3 w-3 text-pear-600" /> {en ? "Private pricelist · confidential" : "Vertrouwelijk · onderling"}
        </span>
      </div>
      <h1 className="font-heading text-3xl sm:text-4xl font-semibold text-strong mt-4">
        {en ? "Video & Fotografie — pricelist" : "Video & Fotografie — prijslijst"}
      </h1>
      <p className="text-muted-fg text-base mt-2 max-w-2xl">
        {en
          ? "For our mutual agreement. Prices include VAT and final edits, unless noted otherwise."
          : "Voor onze onderlinge afspraak. Prijzen incl. btw en eindbewerking, tenzij anders vermeld."}
      </p>

      <div className="mt-8 grid gap-6 sm:grid-cols-2">
        {SECTIONS.map((s) => {
          const Icon = s.icon;
          return (
            <section key={s.title.nl} className="rounded-2xl border border-app surface p-5">
              <h2 className="flex items-center gap-2 font-heading text-lg font-semibold text-strong">
                <Icon className={`h-5 w-5 ${s.accent}`} /> {en ? s.title.en : s.title.nl}
              </h2>
              <ul className="mt-3 divide-y divide-app/50">
                {s.items.map((it) => (
                  <li key={it.nl} className="flex items-center justify-between gap-3 py-2.5">
                    <span className="text-sm text-strong/90 flex items-start gap-2">
                      <Check className="h-3.5 w-3.5 text-pear-500 shrink-0 mt-0.5" />
                      {en ? it.en : it.nl}
                    </span>
                    <span className="font-heading font-semibold text-strong whitespace-nowrap">{it.price}</span>
                  </li>
                ))}
              </ul>
            </section>
          );
        })}
      </div>

      <p className="mt-8 text-xs text-muted-fg">
        {en
          ? "Reels added on request. Free consultation included when you book."
          : "Extra opnamen op aanvraag. Vrijblijvend adviesgesprek inbegrepen bij een boeking."}
      </p>
    </div>
  );
}

function RedirectHome({ en }) {
  React.useEffect(() => { window.location.replace("/"); }, []);
  return <div className="min-h-[40vh] flex items-center justify-center text-muted-fg text-sm">{en ? "Redirecting…" : "Bezig met doorsturen…"}</div>;
}