import React from "react";
import { Link, useParams, Navigate } from "react-router-dom";
import { ArrowLeft, Download, Lightbulb, LayoutGrid } from "lucide-react";
import { useLang } from "../i18n/LanguageContext";
import { usePageSeo } from "../hooks/usePageSeo";
import { KB_ARTICLES } from "../data/knowledgeBase";

export default function KnowledgeBaseArticle() {
  const { id } = useParams();
  const { lang } = useLang();
  const en = lang === "en";
  const article = KB_ARTICLES.find((a) => a.id === id);

  usePageSeo({
    title: article ? (en ? article.title.en : article.title.nl) : "Kennisbank",
    description: article ? (en ? article.tagline.en : article.tagline.nl) : "",
    path: `/kennisbank/${id}`,
  });

  if (!article) return <Navigate to="/kennisbank" replace />;
  const Icon = article.icon;

  return (
    <div className="max-w-7xl mx-auto px-6 lg:px-10 pt-12 lg:pt-16 pb-24" data-testid="page-kb-article">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12">
        {/* Docs-zijbalk: volledige onderwerpenlijst */}
        <aside className="lg:col-span-3 hidden lg:block">
          <div className="lg:sticky lg:top-24">
            <Link to="/kennisbank" className="inline-flex items-center gap-1.5 text-sm font-semibold text-pear-600 hover:underline">
              <LayoutGrid className="h-3.5 w-3.5" /> {en ? "Knowledge base" : "Kennisbank"}
            </Link>
            <p className="mt-5 mb-2 text-[11px] font-semibold uppercase tracking-widest text-muted-fg">
              {en ? "Topics" : "Onderwerpen"}
            </p>
            <nav className="space-y-1 border-l border-[var(--border)]">
              {KB_ARTICLES.map((a) => (
                <Link key={a.id} to={`/kennisbank/${a.id}`}
                  className={`block -ml-px border-l-2 py-1.5 pl-3 text-sm transition ${
                    a.id === article.id
                      ? "border-pear-500 font-semibold text-strong"
                      : "border-transparent text-muted-fg hover:border-[var(--border)] hover:text-strong"
                  }`}
                  data-testid={`kb-nav-${a.id}`}>
                  {a.emoji} {en ? a.title.en : a.title.nl}
                </Link>
              ))}
            </nav>
          </div>
        </aside>

        {/* Main artikel */}
        <article className="lg:col-span-9 min-w-0" data-testid="kb-article">
          {/* Mobile back */}
          <Link to="/kennisbank" className="mb-4 inline-flex items-center gap-1 text-sm font-semibold text-pear-600 hover:underline lg:hidden">
            <ArrowLeft className="h-4 w-4" /> {en ? "All topics" : "Alle onderwerpen"}
          </Link>

          {/* Title block */}
          <div className="flex items-center gap-4">
            <span className={`h-14 w-14 shrink-0 rounded-2xl bg-gradient-to-br ${article.grad} text-white flex items-center justify-center shadow-md`}>
              <Icon className="h-7 w-7" />
            </span>
            <div>
              <h1 className="font-heading text-3xl sm:text-4xl font-light tracking-tight text-strong leading-tight">
                {en ? article.title.en : article.title.nl}
              </h1>
              <p className="mt-1 text-muted-fg">{en ? article.tagline.en : article.tagline.nl}</p>
            </div>
          </div>

          {article.download_pdf && (
            <div className="mt-6 flex flex-wrap items-center gap-3 rounded-2xl border border-[var(--border)] bg-surface p-4" data-testid="kb-download">
              <p className="text-sm text-muted-fg flex-1">{en ? "Take this guide with you — as a PDF." : "Neem deze gids mee — als PDF."}</p>
              <a href={article.download_pdf} download className="inline-flex items-center gap-1.5 btn-primary">
                <Download className="h-4 w-4" /> {en ? "Download PDF" : "Download PDF"}
              </a>
            </div>
          )}

          {/* Intro */}
          <p className="mt-8 text-lg text-muted-fg leading-relaxed max-w-2xl">{en ? article.intro.en : article.intro.nl}</p>

          {/* Sections — clear, informational */}
          <div className="mt-8 space-y-8">
            {article.sections.map((s, i) => (
              <section key={i} className="rounded-2xl border border-[var(--border)] bg-surface p-6 sm:p-7" data-testid="kb-section">
                <h2 className="font-heading text-xl font-medium text-strong flex items-start gap-3">
                  <span className={`mt-1 flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-gradient-to-br ${article.grad} text-[11px] font-bold text-white`}>
                    {i + 1}
                  </span>
                  {en ? s.title.en : s.title.nl}
                </h2>
                <p className="mt-3 text-muted-fg leading-relaxed">{en ? s.body.en : s.body.nl}</p>
                {s.tip && (
                  <div className="mt-4 flex items-start gap-2.5 rounded-xl bg-pear-50 dark:bg-pear-500/10 border border-pear-200 p-3.5 text-sm text-strong/90" data-testid="kb-tip">
                    <Lightbulb className="h-4 w-4 text-pear-600 mt-0.5 shrink-0" />
                    <span><span className="font-semibold text-pear-600">{en ? "Tip" : "Tip"}:&nbsp;</span>{en ? s.tip.en : s.tip.nl}</span>
                  </div>
                )}
              </section>
            ))}
          </div>

          <div className="mt-10 flex items-center justify-between border-t border-[var(--border)] pt-6 text-sm">
            <Link to="/kennisbank" className="inline-flex items-center gap-1.5 font-semibold text-pear-600 hover:underline">
              <ArrowLeft className="h-4 w-4" /> {en ? "All topics" : "Alle onderwerpen"}
            </Link>
            <span className="text-muted-fg text-xs">PearBlue · {en ? "Knowledge base" : "Kennisbank"}</span>
          </div>
        </article>
      </div>
    </div>
  );
}