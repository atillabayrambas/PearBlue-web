import React, { useState } from "react";
import { Link } from "react-router-dom";
import { Bot, Sparkles, MessageSquare, Paintbrush, CreditCard, Users, Workflow, Globe, Check, X, ChevronRight } from "lucide-react";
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
  { icon: Paintbrush, nl: "Website aanpassen", en: "Edit the website",
    d: "Beheerders kunnen via Pearly in het beheerportaal de website definitief aanpassen. Op pearblue.nl is de styling voor publiek een showcase om te testen — tijdelijk, vervalt bij verversen." },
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
    d: "Kies zelf per land (of lokaal) welk model Pearly gebruikt — zie de modelkiezer hieronder." },
];

// Model-keuze per LAND + vlag. Prijzen = verkoopprijzen (Pear-Credits) waar
// PearBlue marge op houdt; bijstellen doe je hier (later evt. via CMS).
// "Lokaal hardware" en "Lokaal model" zijn TWEE aparte keuzes:
//   • Lokaal hardware = apparaat dat bij jou draait (Raspberry Pi, Homey, …),
//     privé én zakelijk, eenmalig vanaf €500.
//   • Lokaal model     = een gratis open-source-LLM die lokaal draait,
//     0 Pear-Credits per gebruik.
const MODELS = [
  {
    flag: "🇺🇸", kind: "cloud", nl: "Verenigde Staten", en: "United States",
    price_nl: "vanaf ≈ 0,1 cr/prompt", price_en: "from ≈ 0.1 cr/prompt",
    models: ["GPT-6-serie", "Claude Sonnet/Opus", "Gemini"],
    uitleg_nl: "De thuisbasis van GPT, Claude en Gemini — Amerikaanse huismerken. Het breedste en meest geavanceerde aanbod van topmodellen.",
    uitleg_en: "Home of GPT, Claude and Gemini — US originals. The broadest and most advanced lineup of top models.",
    pros: [
      { nl: "Meest geavanceerde topmodellen (GPT-6, Claude Opus, Gemini)", en: "Most advanced top models (GPT-6, Claude Opus, Gemini)" },
      { nl: "Breedste keuze en volwassen tooling", en: "Broadest choice and mature tooling" },
      { nl: "Sterk in creatief en zakelijk werk én in AI-media", en: "Strong in creative and business work and AI media" },
    ],
    cons: [
      { nl: "Duurdere top-tiers per gebruik", en: "Pricier top tiers per use" },
      { nl: "Prijzen boven Chinese en Europese instapmodellen", en: "Pricier than Chinese and European entry models" },
    ],
    compare: [
      { nl: "Topmodellen krachtiger dan instap-opties, maar duurder", en: "Top models more powerful than entry options, but pricier" },
      { nl: "GPT-6.3 (Sol) is de nieuwste; je kiest ook eerdere generaties", en: "GPT-6.3 (Sol) is the newest; you can also pick earlier generations" },
    ],
    basis_nl: "Reële kost basis: GPT-6 · Terra ≈ €1/M in · GPT-6 · Sol ≈ €2/M in · Claude Opus ≈ €4/M in.",
    basis_en: "Real base cost: GPT-6 · Terra ≈ €1/M in · GPT-6 · Sol ≈ €2/M in · Claude Opus ≈ €4/M in.",
    versions_nl: "GPT-6.3 (Sol) is de nieuwste; je kunt ook een van de 5 oudere versies kiezen (6.2, 6.1, 6.0, …).",
    versions_en: "GPT-6.3 (Sol) is the newest; you can also pick one of the 5 older versions (6.2, 6.1, 6.0, …).",
    pricing: [
      { model: "GPT-6 · Luna", nl: "≈ 0,1 Pear-Credits / prompt", en: "≈ 0.1 Pear Credits / prompt" },
      { model: "GPT-6 · Terra", nl: "≈ 0,6 Pear-Credits / prompt", en: "≈ 0.6 Pear Credits / prompt" },
      { model: "GPT-6 · Sol", nl: "≈ 1,2 Pear-Credits / prompt", en: "≈ 1.2 Pear Credits / prompt" },
      { model: "GPT-6 · Astra", nl: "≈ 4,8 Pear-Credits / prompt", en: "≈ 4.8 Pear Credits / prompt" },
      { model: "Claude Sonnet", nl: "≈ 1,2 Pear-Credits / prompt", en: "≈ 1.2 Pear Credits / prompt" },
      { model: "Claude Opus", nl: "≈ 2,4 Pear-Credits / prompt", en: "≈ 2.4 Pear Credits / prompt" },
      { model: "Gemini", nl: "≈ 1,0 Pear-Credits / prompt", en: "≈ 1.0 Pear Credits / prompt" },
    ],
    media_nl: "Foto & video-AI: Gemini (beeld/video), Veo (video), Imagen (foto) — indicatief per generatie.",
    media_en: "Image & video AI: Gemini (image/video), Veo (video), Imagen (image) — indicative per generation.",
  },
  {
    flag: "🇪🇺", kind: "cloud", nl: "Europa", en: "Europe",
    price_nl: "vanaf ≈ 0,1 cr/prompt", price_en: "from ≈ 0.1 cr/prompt",
    models: ["Mistral", "Llama 3 (EU)", "GPT (EU-regio)"],
    uitleg_nl: "Europese modellen draaien in EU-datacentra: sterke focus op privacy en GDPR, met solide prestaties.",
    uitleg_en: "European models run in EU datacentres: strong focus on privacy and GDPR, with solid performance.",
    pros: [
      { nl: "Datacentra in Europa — GDPR", en: "EU datacentres — GDPR" },
      { nl: "Privacy-vriendelijk", en: "Privacy-friendly" },
      { nl: "Sterke Franse modellen (Mistral)", en: "Strong French models (Mistral)" },
    ],
    cons: [
      { nl: "Iets kleiner aanbod dan China", en: "Smaller offering than China" },
      { nl: "Gemiddelde prijs per gebruik", en: "Average price per use" },
    ],
    compare: [
      { nl: "Voldoet standaard aan AVG/GDPR-richtlijnen — data blijft in Europa", en: "Standard AVG/GDPR compliance — data stays in Europe" },
      { nl: "Privacyvriendelijker dan een buitenlandse cloud", en: "More privacy-friendly than a foreign cloud" },
    ],
    basis_nl: "Reële kost basis: Mistral ≈ €0,35/M in · Llama ≈ €0,59/M in · Gemini ≈ €1,5/M in.",
    basis_en: "Real base cost: Mistral ≈ €0.35/M in · Llama ≈ €0.59/M in · Gemini ≈ €1.5/M in.",
    versions_nl: "Mistral en Gemini draaien in EU-datacentra (o.a. Ierland) — je kiest de regio en zwaarte van het model zelf.",
    versions_en: "Mistral and Gemini run in EU data centres (incl. Ireland) — you pick the region and model size yourself.",
    pricing: [
      { model: "Mistral", nl: "≈ 0,1 Pear-Credits / prompt", en: "≈ 0.1 Pear Credits / prompt" },
      { model: "Llama 3 (EU)", nl: "≈ 0,2 Pear-Credits / prompt", en: "≈ 0.2 Pear Credits / prompt" },
      { model: "Gemini (EU/Ierland)", nl: "≈ 1,0 Pear-Credits / prompt", en: "≈ 1.0 Pear Credits / prompt" },
    ],
    media_nl: "Foto & video-AI: Gemini (beeld/video), Seedream (foto), Seedance (video) — indicatief per gegenereerd beeld/clip, afhankelijk van tool en resolutie.",
    media_en: "Image & video AI: Gemini (image/video), Seedream (image), Seedance (video) — indicative per generated image/clip, depends on tool and resolution.",
  },
  {
    flag: "🇨🇳", kind: "cloud", nl: "China", en: "China",
    price_nl: "vanaf ≈ 0,1 cr/prompt", price_en: "from ≈ 0.1 cr/prompt",
    models: ["DeepSeek", "Qwen", "Kimi"],
    uitleg_nl: "Chinese AI is sterk in modellen én goedkoop — uitstekende waarde, vooral bekend om sterke code- en taalprestaties.",
    uitleg_en: "Chinese AI is strong in models and cheap — excellent value, especially known for strong coding and language performance.",
    pros: [
      { nl: "Sterk in AI-modellen, én goedkoop", en: "Strong in AI models, and cheap" },
      { nl: "Uitstekend in code (DeepSeek, Qwen)", en: "Excellent at code (DeepSeek, Qwen)" },
      { nl: "Een van de laagste prijzen (DeepSeek)", en: "One of the lowest prices (DeepSeek)" },
    ],
    cons: [
      { nl: "Sommige modellen blinken vooral uit in code, minder in creatief Nederlands/Europese taalwerk", en: "Some models excel mainly at code, less at creative Dutch/European language" },
      { nl: "Content-filters en regionale regelgeving", en: "Content filters and regional regulation" },
      { nl: "Sommige tools minder westers gericht", en: "Some tooling less Western-oriented" },
    ],
    compare: [
      { nl: "Goedkoopste cloud-model (DeepSeek)", en: "Cheapest cloud model (DeepSeek)" },
      { nl: "Code-performance vergelijkbaar of beter dan westerse modellen", en: "Coding performance comparable or better than Western models" },
    ],
    basis_nl: "Reële kost basis: DeepSeek ≈ €0,26/M in · Qwen ≈ €0,15/M in · Kimi ≈ €0,19/M in (uitvoer duur: €15,9/M).",
    basis_en: "Real base cost: DeepSeek ≈ €0.26/M in · Qwen ≈ €0.15/M in · Kimi ≈ €0.19/M in (output pricey: €15.9/M).",
    versions_nl: "DeepSeek en Qwen hebben meerdere generaties/grootten (flash, plus, max) — je kiest zelf welke past.",
    versions_en: "DeepSeek and Qwen come in several generations/sizes (flash, plus, max) — you pick which fits.",
    pricing: [
      { model: "DeepSeek", nl: "≈ 0,1 Pear-Credits / prompt", en: "≈ 0.1 Pear Credits / prompt" },
      { model: "Qwen", nl: "≈ 0,1 Pear-Credits / prompt", en: "≈ 0.1 Pear Credits / prompt" },
      { model: "Kimi", nl: "≈ 1,3 Pear-Credits / prompt", en: "≈ 1.3 Pear Credits / prompt" },
    ],
    media_nl: "Foto & video-AI: Seedream (foto), Seedance (video), Qwen-Image — indicatief per gegenereerd beeld/clip, afhankelijk van tool en resolutie.",
    media_en: "Image & video AI: Seedream (image), Seedance (video), Qwen-Image — indicative per generated image/clip, depends on tool and resolution.",
  },
  {
    flag: "🇬🇧", kind: "cloud", nl: "Verenigd Koninkrijk", en: "United Kingdom",
    price_nl: "vanaf ≈ 1,3 cr/prompt", price_en: "from ≈ 1.3 cr/prompt",
    models: ["GPT-6", "Claude", "Gemini (VK)"],
    uitleg_nl: "VK als regio (geen herkomst): globale topmodellen (GPT-6, Claude, Gemini) gehost in Britse datacentra — nabij, lage latentie en stevige governance.",
    uitleg_en: "UK as a region (not origin): global top models (GPT-6, Claude, Gemini) hosted in UK data centres — close by, low latency and strong governance.",
    pros: [
      { nl: "Stevig en betrouwbaar", en: "Solid and reliable" },
      { nl: "Dichtbij — lage latentie", en: "Close by — low latency" },
    ],
    cons: [
      { nl: "Beperkter aanbod dan China", en: "Smaller offering than China" },
      { nl: "Prijs middelhoog", en: "Mid-range price" },
    ],
    compare: [
      { nl: "Solide middenweg qua prijs en privacy", en: "A solid middle path on price and privacy" },
      { nl: "Prijzen hoger dan China, lager dan de duurste opties", en: "Pricier than China, cheaper than the most expensive options" },
    ],
    basis_nl: "Reële kost basis: GPT-6 · Terra ≈ €1/M in · GPT-6 · Sol ≈ €2/M in · Claude Sonnet ≈ €2/M in · Opus ≈ €4/M in.",
    basis_en: "Real base cost: GPT-6 · Terra ≈ €1/M in · GPT-6 · Sol ≈ €2/M in · Claude Sonnet ≈ €2/M in · Opus ≈ €4/M in.",
    versions_nl: "GPT-6.3 (Sol) is de nieuwste; je kunt ook een van de 5 oudere versies kiezen (6.3 → 6.2, 6.1, 6.0, …).",
    versions_en: "GPT-6.3 (Sol) is the newest; you can also pick one of the 5 older versions (6.3 → 6.2, 6.1, 6.0, …).",
    pricing: [
      { model: "GPT-6 · Terra", nl: "≈ 0,6 Pear-Credits / prompt", en: "≈ 0.6 Pear Credits / prompt" },
      { model: "GPT-6 · Sol", nl: "≈ 1,2 Pear-Credits / prompt", en: "≈ 1.2 Pear Credits / prompt" },
      { model: "GPT-6 · Astra", nl: "≈ 4,8 Pear-Credits / prompt", en: "≈ 4.8 Pear Credits / prompt" },
      { model: "Claude Sonnet", nl: "≈ 1,2 Pear-Credits / prompt", en: "≈ 1.2 Pear Credits / prompt" },
      { model: "Claude Opus", nl: "≈ 2,4 Pear-Credits / prompt", en: "≈ 2.4 Pear Credits / prompt" },
      { model: "Gemini (VK)", nl: "≈ 1,0 Pear-Credits / prompt", en: "≈ 1.0 Pear Credits / prompt" },
    ],
    media_nl: "Foto & video-AI: Gemini (beeld), Seedream (foto) — indicatief per gegenereerd beeld/clip.",
    media_en: "Image & video AI: Gemini (image), Seedream (image) — indicative per generated image/clip.",
  },
  {
    flag: "🖥️", kind: "hardware", nl: "Lokaal hardware", en: "Local hardware",
    price_nl: "eenmalig vanaf €500", price_en: "one-off from €500",
    models: ["Raspberry Pi", "Homey", "eigen apparatuur"],
    uitleg_nl: "Lokaal HARDWARE is een apparaat dat bij jou draait — zoals een Raspberry Pi, Homey of vergelijkbare apparatuur — privé én zakelijk. Eenmalige aanschaf, daarna draait AI volledig op jouw eigen apparatuur.",
    uitleg_en: "Local HARDWARE is a device that runs at your location — like a Raspberry Pi, Homey or similar gear — private and business. A one-off purchase, after which AI runs entirely on your own hardware.",
    pros: [
      { nl: "Geen maandelijkse cloudkosten", en: "No monthly cloud costs" },
      { nl: "Data blijft bij jou thuis", en: "Data stays in your home" },
      { nl: "Werkt offline", en: "Works offline" },
      { nl: "Privé én zakelijk inzetbaar", en: "Usable privately and for business" },
    ],
    cons: [
      { nl: "Lager rekenvermogen dan cloud", en: "Lower compute than cloud" },
      { nl: "Alleen kleinere modellen passen", en: "Only smaller models fit" },
      { nl: "Onderhoud en updates zelf", en: "You handle maintenance and updates" },
      { nl: "Prijs afhankelijk van het systeem", en: "Price depends on the system" },
    ],
    compare: [
      { nl: "Geen per-gebruik Pear-Credits — eenmalige aanschaf", en: "No per-use Pear Credits — one-off purchase" },
      { nl: "Trager dan cloud, maar volledige controle en privacy", en: "Slower than cloud, but full control and privacy" },
    ],
    pricing: [
      { model: "Startsysteem (Raspberry Pi-klasse)", nl: "eenmalig vanaf €500", en: "one-off from €500" },
      { model: "Groter systeem", nl: "hoger, afhankelijk van het systeem", en: "higher, depends on the system" },
    ],
  },
  {
    flag: "🆓", kind: "local", nl: "Lokaal model", en: "Local model",
    price_nl: "Gratis — 0 Pear-Credits", price_en: "Free — 0 Pear Credits",
    models: ["Llama 3 (lokaal)", "Mistral (lokaal)", "Qwen (lokaal)"],
    uitleg_nl: "Lokaal MODEL is een gratis open-source-LLM die lokaal op jouw eigen apparaat draait — zonder Pear-Credits. Geen cloudkosten, volledige privacy, en je blijft eigenaar van de data.",
    uitleg_en: "Local MODEL is a free open-source LLM that runs locally on your own device — without Pear Credits. No cloud cost, full privacy, and you stay owner of the data.",
    pros: [
      { nl: "Gratis per gebruik (0 Pear-Credits)", en: "Free per use (0 Pear Credits)" },
      { nl: "Geen data naar de cloud", en: "No data to the cloud" },
      { nl: "Volledig privé", en: "Fully private" },
    ],
    cons: [
      { nl: "Minder capabel dan cloud-modellen", en: "Less capable than cloud models" },
      { nl: "Vergt technische setup/kennis", en: "Needs technical setup/knowledge" },
      { nl: "Snelheid afhankelijk van je apparaat", en: "Speed depends on your device" },
    ],
    compare: [
      { nl: "Goedkoopste keuze, maar minder sterk per taak", en: "Cheapest option, but less capable per task" },
      { nl: "Combineert mooi met eigen lokaal hardware", en: "Pairs well with your own local hardware" },
    ],
    pricing: [
      { model: "Elke gratis lokale LLM", nl: "Gratis (alleen stroom)", en: "Free (power only)" },
    ],
  },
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
  const [choice, setChoice] = useState(() => {
    try { return localStorage.getItem("pearly_model_country") || ""; } catch (_) { return ""; }
  });
  const pick = (m) => {
    setChoice(m.flag);
    try { localStorage.setItem("pearly_model_country", m.flag); } catch (_) {}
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
                ? "Pearly is the smart assistant of PearBlue: he helps with website issues, answers your questions and can — for fun — temporarily adjust the site's styling."
                : "Pearly is de slimme assistent van PearBlue: hij helpt met website-problemen, beantwoordt al je vragen en kan — even voor de lol — de stijl van de website tijdelijk aanpassen."}
            </p>
            <div className="mt-6 flex flex-wrap gap-3">
              <a href="#modellen" className="btn-primary">{en ? "Choose a model" : "Kies een model"} <Sparkles className="h-4 w-4" /></a>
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
      </section>

      {/* Model-kiezer + detail-blokken */}
      <section id="modellen" className="max-w-7xl mx-auto px-6 lg:px-10 py-14">
        <h2 className="font-heading text-3xl font-medium text-strong flex items-center gap-2"><Globe className="h-6 w-6 text-pear-500" /> {en ? "Choose your AI model" : "Kies je AI-model"}</h2>
        <p className="mt-2 text-muted-fg max-w-2xl">
          {en
            ? "Pick a country's cloud or a local option. Click one to see its models, advantages, disadvantages and the Pear Credits price list."
            : "Kies een land (cloud) of een lokaal alternatief. Klik op een optie om de modellen, voor- en nadelen en de prijslijst in Pear-Credits te zien. Lokaal hardware en lokaal model zijn twee verschillende keuzes."}
        </p>

        <div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {MODELS.map((m) => (
            <button key={m.flag} onClick={() => pick(m)}
              className={`rounded-2xl border p-4 text-left transition ${choice === m.flag ? "border-pear-500 bg-pear-500/5" : "border-app hover:border-pear-500"}`}>
              <div className="flex items-center justify-between">
                <span className="text-3xl">{m.flag}</span>
                {choice === m.flag && <Check className="h-5 w-5 text-pear-500" />}
              </div>
              <div className="mt-2 font-semibold text-strong text-sm">{en ? m.en : m.nl}</div>
              <div className="mt-1 text-sm font-semibold text-pear-600">{en ? m.price_en : m.price_nl}</div>
              <div className="mt-1.5 text-xs text-muted-fg">
                {en ? "Think of models like" : "Denk aan modellen zoals"} {m.models.join(", ")}.
              </div>
              <div className="mt-2 inline-flex items-center gap-1 text-xs text-pear-500 font-semibold">{en ? "Details" : "Bekijk details"} <ChevronRight className="h-3 w-3" /></div>
            </button>
          ))}
        </div>

        {/* Detail-blok voor de gekozen optie */}
        {chosen && (
          <div className="mt-8 rounded-3xl border border-pear-500/30 bg-pear-500/5 surface p-6 lg:p-8" data-testid="model-detail">
            <div className="flex items-start justify-between gap-4">
              <div>
                <div className="flex items-center gap-2"><span className="text-3xl">{chosen.flag}</span><h3 className="font-heading text-2xl font-semibold text-strong">{en ? chosen.en : chosen.nl}</h3></div>
                <p className="mt-2 text-muted-fg max-w-2xl">{en ? chosen.uitleg_en : chosen.uitleg_nl}</p>
              </div>
              <button onClick={() => setChoice("")} aria-label="close" className="shrink-0 text-muted-fg hover:text-strong"><X className="h-5 w-5" /></button>
            </div>

            <div className="mt-6 grid gap-4 lg:grid-cols-2">
              <div className="rounded-2xl border border-app p-4">
                <h4 className="font-heading font-semibold text-strong mb-2">{en ? "Advantages" : "Voordelen"}</h4>
                <ul className="space-y-1.5 text-sm text-muted-fg">
                  {chosen.pros.map((x, i) => <li key={i} className="flex gap-2"><Check className="h-4 w-4 text-emerald-500 shrink-0 mt-0.5" />{en ? x.en : x.nl}</li>)}
                </ul>
              </div>
              <div className="rounded-2xl border border-app p-4">
                <h4 className="font-heading font-semibold text-strong mb-2">{en ? "Disadvantages" : "Nadelen"}</h4>
                <ul className="space-y-1.5 text-sm text-muted-fg">
                  {chosen.cons.map((x, i) => <li key={i} className="flex gap-2"><X className="h-4 w-4 text-red-500 shrink-0 mt-0.5" />{en ? x.en : x.nl}</li>)}
                </ul>
              </div>
            </div>

            <div className="mt-4 rounded-2xl border border-app p-4">
              <h4 className="font-heading font-semibold text-strong mb-2">{en ? "Compared to other models" : "Vergelijking met andere modellen"}</h4>
              <ul className="space-y-1.5 text-sm text-muted-fg">
                {chosen.compare.map((x, i) => <li key={i} className="flex gap-2"><ChevronRight className="h-4 w-4 text-pear-500 shrink-0 mt-0.5" />{en ? x.en : x.nl}</li>)}
              </ul>
            </div>

            <div className="mt-4 rounded-2xl border border-app p-4">
              <h4 className="font-heading font-semibold text-strong mb-2">{en ? "Price list — Pear Credits" : "Prijslijst — Pear-Credits"}</h4>
              <div className="divide-y divide-app/60">
                {chosen.pricing.map((r, i) => (
                  <div key={i} className="flex items-center justify-between gap-4 py-2 text-sm">
                    <span className="text-strong">{r.model}</span>
                    <span className="font-heading font-semibold text-strong whitespace-nowrap">{en ? r.en : r.nl}</span>
                  </div>
                ))}
              </div>
              {chosen.basis_nl && (
                <p className="mt-3 text-xs text-muted-fg">{en ? chosen.basis_en : chosen.basis_nl}</p>
              )}
              {chosen.versions_nl && (
                <p className="mt-2 text-xs text-muted-fg">{en ? chosen.versions_en : chosen.versions_nl}</p>
              )}
              {chosen.media_nl && (
                <p className="mt-2 text-xs font-medium text-pear-600">{en ? chosen.media_en : chosen.media_nl}</p>
              )}
              <p className="mt-2 text-[11px] text-muted-fg">
                {en
                  ? "Method: ±1,000 input + ±400 output tokens per prompt × PearBlue margin; 1 Pear Credit = €0.01. Indicative — actual usage varies."
                  : "Rekenmethode: ±1.000 input- + ±400 output-tokens per prompt × PearBlue-dekkingsmarge; 1 Pear-Credit = €0,01. Indicatief — werkelijk verbruik kan verschillen."}
              </p>
            </div>
          </div>
        )}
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
            <p className="overline mb-4">{en ? "Live showcase" : "Live showcase"}</p>
            <h2 className="font-heading text-3xl font-medium text-strong">{en ? "Two ways — showcase & permanent" : "Twee manieren — showcase & definitief"}</h2>
            <p className="mt-4 text-muted-fg">
              {en
                ? "For the public this page is a showcase: open Pearly bottom-right and ask for a dark theme or accent colour — it applies live, and a refresh resets everything. Admins use Pearly in the management portal to make permanent website changes."
                : "Voor publiek is dit een showcase: open Pearly rechtsonder en vraag om donker thema of een accentkleur — hij past het live toe, en bij verversen staat alles weer normaal. Beheerders gebruiken Pearly in het beheerportaal voor definitieve aanpassingen aan de website."}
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