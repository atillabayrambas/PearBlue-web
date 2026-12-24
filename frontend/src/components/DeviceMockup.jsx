import React from "react";

// DeviceMockup — laat een websites-project zien als desktop-, tablet- en
// mobiel-mockup in één compositie (screenshots in browser/app-frames).
// Wordt gebruikt wanneer een project `mockup_img_desktop/tablet/mobile` heeft.
export default function DeviceMockup({ p, className = "" }) {
  if (!p || !p.mockup_img_desktop) return null;
  return (
    <div className={`absolute inset-0 flex items-center justify-center gap-2.5 sm:gap-4 px-4 sm:px-8 bg-gradient-to-br from-pear-700 via-pear-800 to-emerald-950 ${className}`}>
      {/* Desktop (browser) */}
      <div className="w-[48%] max-w-[70%] rounded-lg bg-slate-900 p-1.5 shadow-2xl ring-1 ring-white/15">
        <div className="flex items-center gap-1.5 px-1 pb-1.5">
          <span className="h-1.5 w-1.5 rounded-full bg-red-400" />
          <span className="h-1.5 w-1.5 rounded-full bg-amber-400" />
          <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
          <div className="ml-2 h-2.5 flex-1 rounded bg-white/10" />
        </div>
        <img src={p.mockup_img_desktop} alt={p.title} loading="lazy" className="w-full rounded-sm" />
      </div>

      {/* Tablet */}
      <div className="w-[30%] rounded-xl bg-slate-900 p-1.5 pb-2 shadow-xl ring-1 ring-white/10">
        <img src={p.mockup_img_tablet} alt="" loading="lazy" className="w-full rounded-lg" />
        <div className="mx-auto mt-1.5 h-1 w-8 rounded-full bg-white/20" />
      </div>

      {/* Mobile */}
      <div className="hidden sm:block w-[16%] rounded-md bg-slate-900 p-1.5 pb-2 shadow-xl ring-1 ring-white/10">
        <div className="mx-auto mb-1.5 h-1 w-5 rounded-full bg-white/20" />
        <img src={p.mockup_img_mobile} alt="" loading="lazy" className="w-full rounded-sm" />
      </div>
    </div>
  );
}