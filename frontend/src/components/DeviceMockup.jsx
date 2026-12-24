import React from "react";

// DeviceMockup — laat een websites-project zien als desktop-, tablet- en
// mobiel-mockup in één gecentreerde, licht overlappende compositie.
// Achtergrond is transparant (de kaart zelf is de bg). Gebruikt wanneer een
// project `mockup_img_desktop/tablet/mobile` heeft.
export default function DeviceMockup({ p, className = "" }) {
  if (!p || !p.mockup_img_desktop) return null;
  return (
    <div className={`absolute inset-0 flex items-center justify-center overflow-hidden ${className}`}>
      <div className="relative h-full w-full" style={{ perspective: "1400px" }}>
        {/* Desktop — gecentreerd, recht */}
        <div className="absolute left-1/2 top-1/2 w-[76%] max-w-[560px] rounded-xl bg-slate-900 p-1.5 pb-2 shadow-[0_30px_60px_-15px_rgba(0,0,0,0.5)] ring-1 ring-white/15"
          style={{ transform: "translate(-50%,-50%) rotate(0deg)" }}>
          <div className="flex items-center gap-1.5 px-1.5 pb-1.5">
            <span className="h-1.5 w-1.5 rounded-full bg-red-400" />
            <span className="h-1.5 w-1.5 rounded-full bg-amber-400" />
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
            <div className="ml-2 h-2.5 flex-1 rounded bg-white/10" />
          </div>
          <img src={p.mockup_img_desktop} alt={p.title} loading="lazy" className="w-full rounded-sm" />
        </div>

        {/* Tablet — LIGGEND (landscape), overlapt rechts VOOR de desktop */}
        <div className="absolute right-[3%] top-[58%] w-[36%] max-w-[210px] rounded-lg bg-slate-900 p-1.5 shadow-[0_25px_45px_-10px_rgba(0,0,0,0.45)] ring-1 ring-white/10"
          style={{ transform: "translateY(-50%) rotate(2deg)" }}>
          <div className="absolute right-1 top-1/2 -translate-y-1/2 h-6 w-1 rounded-full bg-white/15" />
          <img src={p.mockup_img_tablet} alt="" loading="lazy" className="w-full rounded-sm" />
        </div>

        {/* Mobile — overlapt links VOOR de desktop (niet eraf steken) */}
        <div className="absolute left-[13%] top-[58%] w-[16%] max-w-[100px] rounded-md bg-slate-900 p-1.5 pb-1.5 shadow-[0_25px_45px_-10px_rgba(0,0,0,0.45)] ring-1 ring-white/10"
          style={{ transform: "translateY(-50%) rotate(-2deg)" }}>
          <div className="mx-auto mb-1 h-1 w-4 rounded-full bg-white/20" />
          <img src={p.mockup_img_mobile} alt="" loading="lazy" className="w-full rounded-sm" />
        </div>
      </div>
    </div>
  );
}