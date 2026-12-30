import React, { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Download, UserCheck, ListChecks, Megaphone, Link2, Star, TrendingUp, ChevronDown, CheckSquare, Square } from "lucide-react";
import { useLang } from "../i18n/LanguageContext";
import { usePageSeo } from "../hooks/usePageSeo";

const KB_STORAGE = "pb_kb_progress";

const STEPS = [
  {
    key: "profielen", icon: UserCheck, emoji: "🪪",
    grad: "from-emerald-500 to-teal-500",
    title_nl: "Profielen gelijkmaken", title_en: "Align your profiles",
    short_nl: "Eén consistente bedrijfsidentiteit, overal hetzelfde.",
    short_en: "One consistent business identity, everywhere the same.",
    what_nl: "Je bedrijfsgegevens zijn overal hetzelfde en kloppen op elke plek waar klanten je vinden.",
    what_en: "Your business details are identical and correct everywhere clients find you.",
    how_nl: [
      "Controleer naam, adres, telefoonnummer, e-mail, website en openingstijden op elke plek: Google Business Profile, website, socials en gidsen.",
      "Zet je website (en telefoonnummer) ook in je bio of profiel.",
      "Maak typo’s en verschillen overal gelijktrekken — Google wantrouwt tegenstrijdige gegevens.",
    ],
    how_en: [
      "Check name, address, phone, email, website and opening hours everywhere: Google Business Profile, website, socials and directories.",
      "Also put your website (and phone) in your bio or profile.",
      "Fix typos and differences everywhere — Google distrusts conflicting details.",
    ],
    tip_nl: "Begin bij je Google Business Profile en werk van daaruit álle andere plekken bij.",
    tip_en: "Start with your Google Business Profile and update every other place from there.",
  },
  {
    key: "gidsen", icon: ListChecks, emoji: "📇",
    grad: "from-sky-500 to-blue-600",
    title_nl: "Registreer in relevante gidsen", title_en: "Register in relevant directories",
    short_nl: "Meld je aan op de plekken waar klanten je zoeken.",
    short_en: "List yourself where clients are already looking.",
    what_nl: "Hoe het aanpakt: je bedrijf aanmelden op de gidsen die er écht toe doen, met een duidelijke categorie en een link.",
    what_en: "How to approach it: list your business on the directories that actually matter, with a clear category and a link.",
    how_nl: [
      "Meld je aan bij de Kamer van Koophandel en Google Business Profile, plus een paar goed relevante (sector)gidsen — telkens met duidelijke categorie en een link naar je website.",
      "Kies kwaliteit boven kwantiteit: 3–4 sterke plekken is al genoeg om te beginnen.",
      "Bouw rustig op — liever een paar goede registraties dan veel slordige.",
    ],
    how_en: [
      "Register at the Chamber of Commerce and Google Business Profile, plus a few strongly relevant (niche) directories — each with a clear category and a link to your website.",
      "Choose quality over quantity: 3–4 strong listings is enough to start.",
      "Build up slowly — a few good registrations beat many sloppy ones.",
    ],
    tip_nl: "Optioneel: volg social-profielen met dezelfde naam en website voor extra herkenning.",
    tip_en: "Optional: keep social profiles consistent with the same name and website for extra recognition.",
  },
  {
    key: "vermelding", icon: Megaphone, emoji: "📣",
    grad: "from-amber-400 to-orange-500",
    title_nl: "Vraag om een vermelding", title_en: "Ask for a mention",
    short_nl: "Zorg dat anderen over je schrijven — met een link.",
    short_en: "Get others to write about you — with a link.",
    what_nl: "Hoe je het aanpakt: een kort, vriendelijk bericht naar relevante media, blogs of nieuws-sites in jouw regio of sector, met een kant-en-klare voorbeeldtekst.",
    what_en: "How to approach it: a short, friendly pitch to relevant media, blogs or news sites in your region or niche, with a ready-made sample text.",
    how_nl: [
      "Stel een korte voorbeeldtekst op: je verhaal, wat je aanbod bijzonder maakt, en je website erbij.",
      "Stuur dat persoonlijk en kort naar redacties of bloggers die aansluiten op jouw doelgroep.",
      "Maak het makkelijk overnemen: tekst klaar om te plakken, een foto en je link.",
    ],
    how_en: [
      "Draft a short sample text: your story, what makes your offer special, and your website link.",
      "Send it personally and briefly to editors or bloggers that match your audience.",
      "Make it easy to copy-paste: a ready text, a photo and your link.",
    ],
    tip_nl: "Een concreet, herkenbaar verhaal wordt sneller opgepakt dan een algemene pitch.",
    tip_en: "A concrete, relatable story gets picked up faster than a generic pitch.",
  },
  {
    key: "kruislinks", icon: Link2, emoji: "🔗",
    grad: "from-violet-500 to-purple-600",
    title_nl: "Kruislinks met andere bedrijven", title_en: "Cross-links with other businesses",
    short_nl: "Wissel links uit met 3–5 relevante zaken.",
    short_en: "Swap links with 3–5 relevant businesses.",
    what_nl: "Hoe je het aanpakt: vaste vriendschap via links met zaken die elkaar aanvullen, lokale of sector-genoten.",
    what_en: "How to approach it: swap links with businesses that complement you — local or in the same niche.",
    how_nl: [
      "Kies aanvullend i.p.v. concurrerend: een koffietent, sportschool, studio, of een leverancier waar je samenwerkt.",
      "Stel voor: “Ik zet een link naar jullie website op mijn site — zetten jullie de mijne er ook bij?”",
      "Zet de link in een relevante eigen context, zoals een pagina met ‘handige partners’.",
    ],
    how_en: [
      "Pick complementary rather than competing businesses: a cafe, gym, studio, or a supplier you work with.",
      "Propose: “I’ll add a link to your site on mine — would you add mine to yours?”",
      "Place the link in relevant own context, like a ‘useful partners’ section.",
    ],
    tip_nl: "Kies echte, persoonlijke links in relevante omgevingen boven een geraamte-linkspagina.",
    tip_en: "Prefer genuine, personal links in relevant context over a bare links page.",
  },
  {
    key: "reviews", icon: Star, emoji: "⭐",
    grad: "from-rose-400 to-red-500",
    title_nl: "Stimuleer oprechte reviews", title_en: "Gather genuine reviews",
    short_nl: "Bewijs van tevreden klanten, zichtbaar voor iedereen.",
    short_en: "Proof from happy clients, visible to everyone.",
    what_nl: "Hoe je het aanpakt: makkelijk-verdiende reviews verzamelen die ook Google laat meetellen.",
    what_en: "How to approach it: collect reviews that are easy to earn and that Google also counts.",
    how_nl: [
      "Vraag na elke tevreden interactie om een review.",
      "Maak het zo makkelijk mogelijk: QR-code in de winkel, een bord of een link in je berichten.",
      "Streef mettertijd naar 10+ oprechte reviews — dat scheelt merkbaar.",
    ],
    how_en: [
      "Ask for a review after every happy interaction.",
      "Make it as easy as possible: QR code in-store, a sign, or a link in your messages.",
      "Aim over time for 10+ genuine reviews — it noticeably helps.",
    ],
    tip_nl: "Reageer op elke review; dat straalt betrokkenheid uit en moedigt anderen aan.",
    tip_en: "Reply to every review; it shows engagement and encourages others.",
  },
  {
    key: "meten", icon: TrendingUp, emoji: "📈",
    grad: "from-lime-500 to-green-600",
    title_nl: "Meten & groeien", title_en: "Measure & grow",
    short_nl: "Kijk wat werkt en blijf elke maand een link toevoegen.",
    short_en: "See what works and keep adding one link a month.",
    what_nl: "Hoe je het aanpakt: je voortgang bijhouden en daarna consequent blijven bouwen.",
    what_en: "How to approach it: track your progress, then keep building consistently.",
    how_nl: [
      "Check na 2–4 weken je voortgang, bijv. met “link:jouwwebsite.nl” of een SEO-scoretool.",
      "Houd bij welke bronnen je de meeste en beste links opleveren.",
      "Blijf daarna elke maand minstens één kwalitatieve link toevoegen.",
    ],
    how_en: [
      "After 2–4 weeks check your progress, e.g. with “link:yourwebsite.nl” or an SEO scoring tool.",
      "Track which sources bring you the most and best links.",
      "Then keep adding at least one quality link every month.",
    ],
    tip_nl: "Consistentie wint — volhouden is belangrijker dan in één keer alles willen doen.",
    tip_en: "Consistency wins — persistence beats doing it all at once.",
  },
];

const OVERVIEW = [
  { key: "profielen", nl: "Profielen gelijkmaken", en: "Align profiles" },
  { key: "gidsen", nl: "3–4 gidsen + KvK + Google", en: "3–4 directories + CoC + Google" },
  { key: "vermelding", nl: "1 vermeldings-bericht sturen", en: "Send 1 mention request" },
  { key: "kruislinks", nl: "1–2 kruislinks met andere zaken", en: "1–2 cross-links with others" },
  { key: "reviews", nl: "Reviews stimuleren", en: "Gather reviews" },
  { key: "meten", nl: "Meten & groeien", en: "Measure & grow" },
];

export default function KnowledgeBase() {
  const { lang } = useLang();
  const en = lang === "en";
  usePageSeo({
    title: "Kennisbank",
    description:
      "Kennisbank van PearBlue — praktische, interactieve stappenplannen. Vindbaar worden via backlinks, in 6 duidelijke stappen voor elk bedrijf.",
    path: "/kennisbank",
  });
  const [active, setActive] = useState(STEPS[0].key);
  const [done, setDone] = useState(() => {
    try { return JSON.parse(localStorage.getItem(KB_STORAGE) || "{}"); } catch { return {}; }
  });
  useEffect(() => { try { localStorage.setItem(KB_STORAGE, JSON.stringify(done)); } catch {} }, [done]);

  const toggleDone = (k) => setDone((p) => ({ ...p, [k]: !p[k] }));
  const cur = STEPS.find((s) => s.key === active);
  const Icon = cur ? cur.icon : null;
  const doneCount = STEPS.filter((s) => done[s.key]).length;

  return (
    <div className="max-w-7xl mx-auto px-6 lg:px-10 pt-16 lg:pt-24 pb-24" data-testid="page-knowledge-base">
      {/* Hero */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-end mb-14">
        <div className="lg:col-span-8">
          <p className="overline mb-4">📚 {en ? "Knowledge base" : "Kennisbank"}</p>
          <motion.h1 initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6 }}
            className="font-heading text-4xl sm:text-5xl lg:text-6xl font-light tracking-tighter text-strong leading-[1.05]">
            {en ? "Get found via trustworthy backlinks" : "Vindbaar worden via backlinks"}
          </motion.h1>
          <p className="mt-5 text-lg text-muted-fg leading-relaxed max-w-2xl">
            {en
              ? "Links to your website are votes. Every reliable link counts as a trust signal and can lift you in search results. This guide walks you through 6 practical steps — relevant for any business, in any region or sector."
              : "Links naar je website zijn stemmen. Elke betrouwbare link telt mee als vertrouwenssignaal en kan je hoger in de zoekresultaten zetten. Deze gids neemt je in 6 praktische stappen mee — relevant voor elk bedrijf, in elke regio of sector."}
          </p>
        </div>
        <div className="lg:col-span-4 lg:text-right">
          <a href="/documents/kennisbank-backlinks.pdf" download
            className="inline-flex items-center gap-2 btn-primary">
            <Download className="h-4 w-4" /> {en ? "Download as PDF" : "Download als PDF"}
          </a>
          <p className="text-xs text-muted-fg mt-2">
            {en ? "General 6-step guide · free to keep" : "Algemene 6-stap gids · vrij te bewaren"}
          </p>
        </div>
      </div>

      {/* Interactieve onderwerpen — grid van kaarten, klik om te openen */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {STEPS.map((s) => {
          const SIcon = s.icon;
          const isOpen = active === s.key;
          return (
            <button key={s.key} onClick={() => setActive(isOpen ? null : s.key)}
              className={`text-left rounded-2xl border p-5 transition-all outline-none ${isOpen ? "border-pear-500 ring-1 ring-pear-500/30" : "border-app surface hover:border-pear-300"}`}
              data-testid={`kb-topic-${s.key}`}>
              <div className="flex items-center justify-between">
                <span className={`h-11 w-11 rounded-xl bg-gradient-to-br ${s.grad} text-white flex items-center justify-center shadow-sm`}>
                  <SIcon className="h-5 w-5" />
                </span>
                <span className="text-2xl">{s.emoji}</span>
              </div>
              <h3 className="font-heading font-semibold text-strong mt-4">{en ? s.title_en : s.title_nl}</h3>
              <p className="text-sm text-muted-fg mt-1 leading-relaxed">{en ? s.short_en : s.short_nl}</p>
              <span className={`mt-4 inline-flex items-center gap-1 text-xs font-semibold ${isOpen ? "text-pear-600" : "text-muted-fg"}`}>
                {en ? (isOpen ? "Showing how…" : "Learn how") : (isOpen ? "Toont hoe…" : "Leer hoe")}
              </span>
            </button>
          );
        })}
      </div>

      {/* Detailpaneel van de geselecteerde stap */}
      <AnimatePresence mode="wait">
        {cur && (
          <motion.section key={cur.key} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
            className="mt-10 rounded-3xl surface border border-app p-7 sm:p-9" data-testid="kb-detail">
            <div className="flex items-center gap-4">
              <span className={`h-14 w-14 rounded-2xl bg-gradient-to-br ${cur.grad} text-white flex items-center justify-center shadow-md`}>
                <Icon className="h-7 w-7" />
              </span>
              <div>
                <p className="text-xs uppercase tracking-widest text-pear-600 font-semibold">
                  {en ? "Topic" : "Onderwerp"} — {cur.emoji}
                </p>
                <h2 className="font-heading text-2xl sm:text-3xl font-medium text-strong">{en ? cur.title_en : cur.title_nl}</h2>
              </div>
            </div>
            <p className="mt-5 text-muted-fg leading-relaxed max-w-3xl">{en ? cur.what_en : cur.what_nl}</p>
            <h4 className="mt-6 font-heading font-semibold text-strong flex items-center gap-2">
              <ChevronDown className="h-4 w-4 text-pear-500" />
              {en ? "How to approach it" : "Zo pak je het aan"}
            </h4>
            <ul className="mt-3 space-y-2.5 max-w-3xl">
              {(en ? cur.how_en : cur.how_nl).map((h, i) => (
                <li key={i} className="flex items-start gap-2.5 text-muted-fg leading-relaxed">
                  <span className="mt-2 h-2 w-2 shrink-0 rounded-full bg-pear-500" />
                  <span>{h}</span>
                </li>
              ))}
            </ul>
            <div className="mt-6 rounded-2xl bg-pear-50 dark:bg-pear-500/10 border border-pear-200 p-4 text-sm text-strong/90 max-w-3xl" data-testid="kb-tip">
              <span className="font-semibold text-pear-600">💡 Tip:&nbsp;</span>{en ? cur.tip_en : cur.tip_nl}
            </div>
          </motion.section>
        )}
      </AnimatePresence>

      {/* Snel-overzicht checklist */}
      <section className="mt-14" data-testid="kb-overview">
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-heading text-2xl font-medium text-strong">✅ {en ? "Quick overview" : "Snel-overzicht"}</h3>
          <span className="text-sm text-muted-fg">{doneCount}/6</span>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {OVERVIEW.map((o) => (
            <button key={o.key} onClick={() => toggleDone(o.key)}
              className={`flex items-center gap-3 rounded-xl border px-4 py-3 text-sm text-left transition ${done[o.key] ? "border-pear-300 bg-pear-50/50 dark:bg-pear-500/5 text-strong" : "border-app surface text-muted-fg hover:border-pear-300"}`}
              data-testid={`kb-check-${o.key}`}>
              {done[o.key] ? <CheckSquare className="h-5 w-5 text-pear-500 shrink-0" /> : <Square className="h-5 w-5 text-muted-fg shrink-0" />}
              <span className={done[o.key] ? "line-through opacity-60" : ""}>{en ? o.en : o.nl}</span>
            </button>
          ))}
        </div>
        <p className="mt-4 text-xs text-muted-fg">
          {en ? "Your progress is saved on this device." : "Je voortgang wordt op dit apparaat onthouden."}
        </p>
      </section>
    </div>
  );
}