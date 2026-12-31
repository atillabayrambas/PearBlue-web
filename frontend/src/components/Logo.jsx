import React, { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useTheme } from "../theme/ThemeContext";

// TIJDELIJKE LOGO-SWITCH (oud ↔ nieuw) — voor de preview.
const OLD_LIGHT = "https://customer-assets-gfyr7b9c.emergentagent.net/job_sheet-converter-68/artifacts/q9h768hj_PearBlue%20logo-03.webp"; // origineel, licht thema
const OLD_DARK = "https://customer-assets-gfyr7b9c.emergentagent.net/job_sheet-converter-68/artifacts/0iemi3i5_PearBlue%20logo-04.webp"; // origineel, donker thema
const OLD_ICON_ONLY = "https://customer-assets-gfyr7b9c.emergentagent.net/job_sheet-converter-68/artifacts/djwgz9jk_PearBlue%20logo-10.webp"; // pear-only, geen tekst
const NEW_LIGHT = "/images/logo-preview.png"; // nieuw logo (peer + wordmark)
const NEW_DARK = "/images/logo-preview.png";
const LOGO_KEY = "pb_logo_choice"; // "old" | "new"

export const Logo = ({ size = 40, showText = true, iconOnly = false, className = "", showSwitch = false }) => {
  const { resolved } = useTheme();
  const location = useLocation();
  const navigate = useNavigate();
  const [choice, setChoice] = useState(() => {
    try { return localStorage.getItem(LOGO_KEY) || "new"; } catch { return "new"; }
  });
  const isNew = choice === "new";

  const toggle = () => {
    const next = isNew ? "old" : "new";
    setChoice(next);
    try { localStorage.setItem(LOGO_KEY, next); } catch {}
  };

  const lightSrc = isNew ? NEW_LIGHT : OLD_LIGHT;
  const darkSrc = isNew ? NEW_DARK : OLD_DARK;
  const iconSrc = isNew ? NEW_LIGHT : OLD_ICON_ONLY;
  const src = iconOnly ? iconSrc : (resolved === "dark" ? darkSrc : lightSrc);

  // If we're already on '/', clicking the logo should refresh the page.
  const onClick = (e) => {
    if (location.pathname === "/") {
      e.preventDefault();
      window.scrollTo({ top: 0, behavior: "smooth" });
      setTimeout(() => window.location.reload(), 200);
    } else {
      e.preventDefault();
      navigate("/");
      window.scrollTo({ top: 0, behavior: "instant" });
    }
  };

  return (
    <div className={`relative inline-flex ${className}`}>
      <Link to="/" onClick={onClick} className="inline-flex items-center" data-testid="brand-logo" aria-label="PearBlue home">
        {(showText && !iconOnly) ? (
          <img src={src} alt="PearBlue" style={{ height: size }} className="w-auto" />
        ) : iconOnly ? (
          <img src={iconSrc} alt="PearBlue" style={{ height: size }} className="w-auto" />
        ) : (
          <span
            className="relative block overflow-hidden shrink-0"
            style={{ width: size, height: size }}
            aria-hidden="true"
          >
            <img
              src={src}
              alt=""
              style={{
                height: size,
                width: "auto",
                maxWidth: "none",
                objectFit: "cover",
                objectPosition: "left center",
                position: "absolute",
                left: 0,
                top: 0,
              }}
            />
          </span>
        )}
      </Link>

      {showSwitch && (
        <button
          type="button"
          onMouseDown={(e) => e.preventDefault()}
          onClick={toggle}
          title="Tijdelijke switch oud / nieuw logo"
          data-testid="logo-switch"
          className="absolute -top-2.5 -right-2.5 z-30 rounded-full bg-slate-900/85 px-2 py-0.5 text-[9px] font-semibold text-white shadow hover:bg-slate-700"
        >
          {isNew ? "nieuw" : "oud"}
        </button>
      )}
    </div>
  );
};