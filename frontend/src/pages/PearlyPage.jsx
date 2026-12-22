import React from "react";
import { Link } from "react-router-dom";
import { Bot, Sparkles, MessageSquare, Paintbrush, CreditCard, Users, Workflow, ShieldCheck } from "lucide-react";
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
  { icon: CreditCard, nl: "2. Betaal per gebruik", en: "2. Pay per use",
    d: "Elk antwoord kost Pear Credits: prijs = 2× de OpenRouter-kost (100% marge, dus transparant en zonder verrassingen)." },
  { icon: Users, nl: "3. Mens bij lastige zaken", en: "3. Human for tricky cases",
    d: "Kan Pearly het niet zelf? Dan wordt het doorgezet naar PearBlue en krijg je 90% van de credits terug." },
  { icon: ShieldCheck, nl: "4. Betrouwbaar", en: "4. Trusted",
    d: "Op OpenRouter (Deepseek). Snel, veilig, en jij houdt de marge." },
];

export default function PearlyPage() {
  const { lang } = useLang();
  const en = lang === "en";
  usePageSeo({ title: "Pearly — PearBlue AI-assistent", description: "Alles over Pearly: de AI-assistent van PearBlue, op basis van Pear Credits.", path: "/pearly" });
  const f = FEATURES(en);
  const s = STEPS(en);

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
                ? "Pearly is de slimme assistent van PearBlue: hij helpt met website-problemen, beantwoordt al je vragen en kan — even voor de lol — de stijl van de website tijdelijk aanpassen."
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
        <h2 className="font-heading text-3xl font-medium text-strong">{en ? "Wat kan hij?" : "What can he do?"}</h2>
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

      {/* Tijdelijke styling */}
      <section className="max-w-7xl mx-auto px-6 lg:px-10 py-14">
        <div className="grid lg:grid-cols-2 gap-10 items-center rounded-3xl border border-app surface p-8 lg:p-12">
          <div>
            <p className="overline mb-4">{en ? "Live demo" : "Live demo"}</p>
            <h2 className="font-heading text-3xl font-medium text-strong">{en ? "Pas de site even aan — verdwijnt bij verversen" : "Pas de site even aan — verdwijnt bij verversen"}</h2>
            <p className="mt-4 text-muted-fg">
              {en
                ? "Open Pearly rechtsonder en vraag bijvoorbeeld om donker thema of een andere accentkleur. Pearly past de stijl op de pagina direct toe, alleen binnen je huidige sessie. Zodra je ververst, staat alles weer op normaal."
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