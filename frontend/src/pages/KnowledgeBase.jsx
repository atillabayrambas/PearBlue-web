import React from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { FileText, ArrowRight } from "lucide-react";
import { useLang } from "../i18n/LanguageContext";
import { usePageSeo } from "../hooks/usePageSeo";
import { KB_ARTICLES } from "../data/knowledgeBase";

export default function KnowledgeBase() {
  const { lang } = useLang();
  const en = lang === "en";
  usePageSeo({
    title: "Kennisbank",
    description: "Kennisbank van PearBlue — praktische onderwerpen om zelf mee aan de slag te gaan. Kies een onderwerp en open de volledige uitleg.",
    path: "/kennisbank",
  });

  return (
    <div className="max-w-5xl mx-auto px-6 lg:px-10 pt-16 lg:pt-24 pb-24" data-testid="page-knowledge-base">
      <p className="overline mb-4">📚 {en ? "Knowledge base" : "Kennisbank"}</p>
      <motion.h1 initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6 }}
        className="font-heading text-4xl sm:text-5xl font-light tracking-tighter text-strong leading-[1.05]" data-testid="kb-title">
        {en ? "Learn how to approach things" : "Leer hoe je dingen aanpakt"}
      </motion.h1>
      <p className="mt-5 text-lg text-muted-fg leading-relaxed max-w-2xl">
        {en
          ? "Choose a topic below and open the full, step-by-step explanation. Clear, practical and useful on its own."
          : "Kies hieronder een onderwerp en open de volledige, stap-voor-stap uitleg. Duidelijk, praktisch en direct bruikbaar."}
      </p>

      <div className="mt-10 grid grid-cols-1 sm:grid-cols-2 gap-4">
        {KB_ARTICLES.map((a, i) => {
          const Icon = a.icon;
          return (
            <motion.div key={a.id} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4, delay: i * 0.05 }}>
              <Link to={`/kennisbank/${a.id}`}
                className="group relative flex h-full flex-col rounded-2xl border border-app surface p-6 transition hover:border-pear-300 hover:shadow-sm"
                data-testid={`kb-article-${a.id}`}>
                <div className="flex items-center justify-between">
                  <span className={`h-12 w-12 rounded-xl bg-gradient-to-br ${a.grad} text-white flex items-center justify-center shadow-sm`}>
                    <Icon className="h-5 w-5" />
                  </span>
                  {a.download_pdf && (
                    <span className="inline-flex items-center gap-1 rounded-full border border-pear-200 bg-pear-50 px-2.5 py-1 text-[11px] font-semibold text-pear-600 dark:bg-pear-500/10">
                      <FileText className="h-3 w-3" /> PDF
                    </span>
                  )}
                </div>
                <h2 className="font-heading font-semibold text-strong mt-5 text-lg">{en ? a.title.en : a.title.nl}</h2>
                <p className="text-sm text-muted-fg mt-1 leading-relaxed flex-1">{en ? a.tagline.en : a.tagline.nl}</p>
                <span className="mt-4 inline-flex items-center gap-1.5 text-sm font-semibold text-pear-600 group-hover:gap-2.5 transition-all">
                  {en ? "Open article" : "Open onderwerp"} <ArrowRight className="h-4 w-4" />
                </span>
              </Link>
            </motion.div>
          );
        })}
      </div>

      <p className="mt-10 text-xs text-muted-fg max-w-xl">
        {en
          ? "All guides are general and apply to any business or website. More topics are added regularly."
          : "Alle gidsen zijn algemeen en gelden voor elk bedrijf of elke website. Er worden regelmatig onderwerpen toegevoegd."}
      </p>
    </div>
  );
}