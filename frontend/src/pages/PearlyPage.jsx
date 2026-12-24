import React, { useState } from "react";
import { Link } from "react-router-dom";
import { Bot, Sparkles, MessageSquare, Paintbrush, CreditCard, Users, Workflow, ShieldCheck, Globe, Check, ChevronDown } from "lucide-react";
import { useLang } from "../i18n/LanguageContext";
import { usePageSeo } from "../hooks/usePageSeo";

const IMG = {
  hero: "https://images.unsplash.com/photo-1677442136019-21780ecad995?auto=format&fit=crop&w=1200&q=85",
  robot: "https://images.unsplash.com/photo-1531746790731-6c087fecd65a?auto=format&fit=crop&w=900&q=85",
  code: "https://images.unsplash.com/photo-1555066931-4365d14bab8c?auto=format&fit=crop&w=900&q=85",
  chip: "https://images.unsplash.com/photo-1518770660439-4636190af475?auto=format&fit=crop&w=900&q=85",
  design: "https://images.unsplash.com/photo-1561070791-2526d30994b5?auto=format&fit=crop&w=900&q=85",
};

const FEATURES = (en) => [
  { icon: MessageSquare, nl: "Website-assistent", en: "Website assistant",
    d: "Beantwoordt vragen over de website, hosting, domeinen, mail en AI-diensten — in jouw taal." },
  { icon: Workflow, nl: "Automatiseringen & AI-apps", en: "Automations & AI apps",
    d: "Koppelingen tussen je tools, AI-applicaties en oneindige automatiseringsflows op basis van Pear Credits." },
  { icon: Paintbrush, nl: "Stijl-demo (tijdelijk)", en: "Styling demo (temporary)",
    d: "Vraag Pearly om donker thema of een accentkleur en hij past de site direct aan. Bij verversen staat alles weer normaal." },
  { icon: Bot, nl: "Eigen assistent", en: "Your own assistant",
    d: "Een privé AI-assistent gekoppeld aan jouw documenten en systemen, onder jouw merk." },
];

const STEPS = (en) => [
  { icon: MessageSquare, nl: "1. Stel een vraag", en: "1. Ask a question",
    d: "Type je vraag in het rondje rechtsonder." },
  { icon: CreditCard, nl: "2. Betaal met Pear Credits", en: "2. Pay with Pear Credits",
    d: "Elk antwoord kost Pear Credits — betaalbaar en per gebruik, zonder verborgen kosten." },
  { icon: Users, nl: "3. Mens bij lastige zaken", en: "3. Human for tricky cases",
    d: "Kan Pearly het niet zelf? Dan wordt het doorgezet naar PearBlue en krijg je 90% van de credits terug." },
  { icon: Globe, nl: "4. Kies je model", en: "4. Choose your model",
    d: "Je kiest zelf per land welk AI-cloud-model Pearly gebruikt — zie de keuzeknop hieronder." },
];

// Model-keuze per LAND + vlag. Per land: indicatieve Pear-Credits-prijs die
// PearBlue als verkoopprijs hanteert (zodanig dat er marge op zit), plus
// voorbeeld-modellen ("Denk aan modellen zoals …"). Prijzen bijstellen doe je
// hier in de code (of later via CMS).
const MODELS = [
  { flag: "🇺🇸", nl: "Verenigde Staten", en: "United States",
    price_nl: "Pear-Credits vanaf €15/mnd", price_en: "Pear Credits from €15/mo",
    models: ["ChatGPT (GPT)", "Claude", "Gemini"],
    hint_nl: "Zeer snel en breed.", hint_en: "Very fast and broad." },
  { flag: "🇪🇺", nl: "Europa", en: "Europe",
    price_nl: "Pear-Credits vanaf €18/mnd", price_en: "Pear Credits from €18/mo",
    models: ["Mistral", "Llama 3 (EU)", "GPT (EU-regio)"],
    hint_nl: "Lokale datacentra, GDPR.", hint_en: "Local datacentres, GDPR." },
  { flag: "🇨🇳", nl: "China", en: "China",
    price_nl: "Pear-Credits vanaf €9/mnd", price_en: "Pear Credits from €9/mo",
    models: ["DeepSeek", "Qwen", "Kimi"],
    hint_nl: "Sterk in AI-modellen én goedkoop.", hint_en: "Strong in AI models and cheap." },
  { flag: "🇬🇧", nl: "Verenigd Koninkrijk", en: "United Kingdom",
    price_nl: "Pear-Credits vanaf €16/mnd", price_en: "Pear Credits from €16/mo",
    models: ["GPT/Claude (VK-regio)", "Llama 3"],
    hint_nl: "Stevig en betrouwbaar.", hint_en: "Solid and reliable." },
  { flag: "🖥️", nl: "Lokaal (eigen hardware)", en: "Local (your hardware)",
    price_nl: "eenmalig vanaf €500", price_en: "one-off from €500",
    models: ["Afhankelijk van je systeem"],
    hint_nl: "Volledige controle, maar nadelen t.o.v. cloud: afhankelijk van je systeem, minder snelheids-updates en extra energie.",
    hint_en: "Full control, but trade-offs vs cloud: depends on your system, slower updates and extra power." },
];

const PRICING = (en) => [
  { nl: "Pearly AI-chat op de website", en: "Pearly AI chat on the website", p: en ? "Free demo" : "Gratis demo" },
  { nl: "Pear Credits — prepaid AI-tegoed", en: "Pear Credits — prepaid AI balance", p: "€29 – €149/mnd" },
  { nl: "Eigen AI-assistent (setup)", en: "Your own AI assistant (setup)", p: "€450 eenmalig" },
  { nl: "Eigen AI-assistent (beheer)", en: "Your own AI assistant (management)", p: "€49/mnd" },
  { nl: "AI-website met koppelingen & automatiseringen", en: "AI website with integrations & automations", p: "€350 setup" },
  { nl: "AI Domotica — slimme automatisering", en: "AI Domotica — smart automation", p: "vanaf €120" },
  { nl: "Maatwerk AI-applicatie", en: "Custom AI application", p: en ? "from €500" : "vanaf €500" },
];

export default function PearlyPage() {
  const { lang } = useLang();
  const en = lang === "en";
  usePageSeo({ title: "Pearly — PearBlue AI-assistent", description: "Alles over Pearly: de AI-assistent van PearBlue, op basis van Pear Credits.", path: "/pearly" });
  const f = FEATURES(en);
  const s = STEPS(en);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [choice, setChoice] = useState(() => {
    try { return localStorage.getItem("pearly_model_country") || ""; } catch (_) { return ""; }
  });
  const pick = (idx) => {
    const c = MODELS[idx];
    setChoice(c.flag);
    try { localStorage.setItem("pearly_model_country", c.flag); } catch (_) {}
    setPickerOpen(false);
  };
  const chosen = MODELS.find((m) => m.flag === choice);

  return (
    <div data-testid="page-pearly">
      <section className="max-w-7xl mx-auto px-6 lg:px-10 pt-16 lg:pt-24 pb-12">
        <div className="grid lg:grid-cols-2 gap-10 items-center">
          <div>
            <p className="overline mb-4">{en ? "PearBlue AI assistant" : "PearBlue AI-assistent"}</p>
            <h1 className="font-heading text-4xl sm:text-5xl lg:text-6xl font-light tracking-tighter text-strong leading-[1.05]">
              Meet <span className="inline-flex items-center gap-2">Pearly <Bot className="h-8 w-8 text-pear-500" /></span>
            </h1>
            <p className="mt-5 text-lg text-muted-fg max-w-xl">
              {en
                ? "Pearly is the smart assistant of PearBlue: he helps with website issues, answers all your questions and can — just for fun — temporarily adjust the site's styling."
                : "Pearly is de slimme assistent van PearBlue: hij helpt met website-problemen, beantwoordt al je vragen en kan — even voor de lol — de stijl van de website tijdelijk aanpassen."}
            </p>
            <div className="mt-6 flex flex-wrap gap-3">
              <a href="#hoe" className="btn-primary">{en ? "How it works" : "Zo werkt het"} <Sparkles className="h-4 w-4" /></a>
              <Link to="/portfolio" className="btn-secondary">{en ? "Our work" : "Ons werk"}</Link>
            </div>
          </div>
          <div className="relative rounded-3xl overflow-hidden border border-app aspect-[4/3]">
            <img src={IMG.hero} alt="Pearly AI" className="w-full h-full object-cover" />
            <div className="absolute bottom-4 left-4 flex items-center gap-2 rounded-full bg-white/90 backdrop-blur px-3 py-1.5 text-xs font-semibold text-strong">
              <Bot className="h-4 w-4 text-pear-600" /> Pearly is live — probeer het 🍐
            </div>
          </div>
        </div>
      </section>

      {/* Wat kan Pearly */}
      <section className="max-w-7xl mx-auto px-6 lg:px-10 py-14">
        <h2 className="font-heading text-3xl font-medium text-strong">{en ? "What can he do?" : "Wat kan hij?"}</h2>
        <div className="mt-8 grid gap-5 sm:grid-cols-2">
          {f.map((x) => {
            const Icon = x.icon;
            return (
              <div key={x.nl} className="rounded-2xl border border-app surface p-6">
                <div className="flex items-center gap-2 text-pear-500"><Icon className="h-5 w-5" /><span className="text-sm font-semibold text-strong">{en ? x.en : x.nl}</span></div>
                <p className="mt-2 text-sm text-muted-fg">{x.d}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Zo werkt het */}
      <section id="hoe" className="max-w-7xl mx-auto px-6 lg:px-10 py-14">
        <h2 className="font-heading text-3xl font-medium text-strong">{en ? "How it works" : "Zo werkt het"}</h2>
        <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {s.map((x) => {
            const Icon = x.icon;
            return (
              <div key={x.nl} className="rounded-2xl border border-app surface p-5">
                <Icon className="h-6 w-6 text-pear-500" />
                <h3 className="mt-3 font-heading font-semibold text-strong">{en ? x.en : x.nl}</h3>
                <p className="mt-1.5 text-sm text-muted-fg">{x.d}</p>
              </div>
            );
          })}
        </div>

        {/* Model-keuze per land */}
        <div className="mt-10 rounded-2xl border border-app surface p-6 lg:p-8">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h3 className="font-heading text-xl font-semibold text-strong flex items-center gap-2"><Globe className="h-5 w-5 text-pear-500" /> {en ? "Choose your AI model" : "Kies je AI-model"}</h3>
              <p className="mt-1 text-sm text-muted-fg max-w-xl">
                {en
                  ? "Pick which country's cloud the AI runs in — each option is a provider region. You keep full control."
                  : "Kies in welk land de AI draait — elke optie is een cloudregio. De modelnamen blijven voor jou, hier tel je alleen het land."}
              </p>
            </div>
            <button type="button" onClick={() => setPickerOpen((o) => !o)}
              className="btn-primary inline-flex items-center gap-2">
              {choice ? `${choice} ${en ? "selected" : "gekozen"}` : (en ? "Choose a country" : "Kies een land")} <ChevronDown className="h-4 w-4" />
            </button>
          </div>

          {pickerOpen && (
            <div className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              {MODELS.map((m, i) => (
                <button key={i} onClick={() => pick(i)}
                  className={`rounded-2xl border p-4 text-left transition ${choice === m.flag ? "border-pear-500 bg-pear-500/5" : "border-app hover:border-pear-500"}`}>
                  <div className="text-3xl">{m.flag}</div>
                  <div className="mt-2 font-semibold text-strong text-sm">{en ? m.en : m.nl}</div>
                  <div className="mt-1 text-sm font-semibold text-pear-600">{en ? m.price_en : m.price_nl}</div>
                  <div className="mt-1.5 text-xs text-muted-fg">
                    {en ? "Think of models like" : "Denk aan modellen zoals"} {m.models.join(", ")}.
                  </div>
                  <div className="mt-1 text-xs text-muted-fg">{en ? m.hint_en : m.hint_nl}</div>
                </button>
              ))}
            </div>
          )}

          {choice && (
            <p className="mt-4 text-sm text-muted-fg">
              {en ? `Your AI runs in: ${chosen?.flag} ${chosen?.en}.` : `Jouw AI draait in: ${chosen?.flag} ${chosen?.nl}.`}
              {choice === "🖥️" && " " + (en ? "Local setup needs more technical work." : "Lokaal vraagt meer technisch werk.")}
            </p>
          )}
        </div>
      </section>

      {/* Prijzen Pearly / Pear Credits */}
      <section className="max-w-7xl mx-auto px-6 lg:px-10 py-14">
        <div className="max-w-3xl mx-auto rounded-3xl border border-app surface p-8 lg:p-10">
          <p className="overline mb-3">{en ? "Pricing" : "Prijzen"}</p>
          <h2 className="font-heading text-3xl font-medium text-strong">{en ? "Pearly & Pear Credits" : "Pearly & Pear Credits"}</h2>
          <p className="mt-3 text-muted-fg">
            {en
              ? "Pay per use with Pear Credits — transparent and fair. You only pay for what you actually use."
              : "Betaal per gebruik met Pear Credits — transparant en eerlijk. Je betaalt alleen voor wat je echt gebruikt."}
          </p>
          <div className="mt-6 divide-y divide-app">
            {PRICING(en).map((r) => (
              <div key={r.nl} className="flex items-center justify-between gap-4 py-3">
                <span className="text-sm text-strong">{en ? r.en : r.nl}</span>
                <span className="font-heading font-semibold text-strong whitespace-nowrap">{r.p}</span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Tijdelijke styling */}
      <section className="max-w-7xl mx-auto px-6 lg:px-10 py-14">
        <div className="grid lg:grid-cols-2 gap-10 items-center rounded-3xl border border-app surface p-8 lg:p-12">
          <div>
            <p className="overline mb-4">{en ? "Live demo" : "Live demo"}</p>
            <h2 className="font-heading text-3xl font-medium text-strong">{en ? "Adjust the site live — gone on refresh" : "Pas de site even aan — verdwijnt bij verversen"}</h2>
            <p className="mt-4 text-muted-fg">
              {en
                ? "Open Pearly bottom-right and ask to switch to dark mode or change the accent color. Pearly applies the style directly, only within your current session. A refresh resets everything."
                : "Open Pearly rechtsonder en vraag bijvoorbeeld om donker thema of een andere accentkleur. Pearly past de stijl op de pagina direct toe, alleen binnen je huidige sessie. Zodra je ververst, staat alles weer op normaal."}
            </p>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <img src={IMG.design} alt="theme" className="rounded-2xl border border-app object-cover h-40 w-full" />
            <img src={IMG.chip} alt="ai" className="rounded-2xl border border-app object-cover h-40 w-full" />
            <img src={IMG.code} alt="code" className="rounded-2xl border border-app object-cover h-40 w-full" />
            <img src={IMG.robot} alt="robot" className="rounded-2xl border border-app object-cover h-40 w-full" />
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="max-w-7xl mx-auto px-6 lg:px-10 py-16">
        <div className="relative rounded-3xl overflow-hidden bg-pear-900 text-white p-10 lg:p-14">
          <div className="pear-blob bg-pear-500 w-[380px] h-[380px] top-[-120px] right-[-80px]" />
          <div className="relative flex flex-col md:flex-row md:items-center md:justify-between gap-6">
            <div>
              <h3 className="font-heading text-3xl sm:text-4xl font-medium tracking-tight leading-tight max-w-md">
                {en ? "Try Pearly on this site" : "Probeer Pearly hier op de site"}
              </h3>
              <p className="mt-3 text-white/70 max-w-md">
                {en ? "Tap the 🍐 round button bottom-right and ask away." : "Klik op het 🍐-rondje rechtsonder en vraag maar raak."}
              </p>
            </div>
            <Link to="/contact" className="btn-primary self-start">{en ? "Contact" : "Contact"}</Link>
          </div>
        </div>
      </section>
    </div>
  );
}