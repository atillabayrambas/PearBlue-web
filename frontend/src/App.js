import React, { useEffect, useState } from "react";
import axios from "axios";
import "@/App.css";
import { BrowserRouter, Routes, Route, useLocation } from "react-router-dom";
import PearlyApp from "./pages/PearlyApp";
import { LanguageProvider } from "@/i18n/LanguageContext";
import { ThemeProvider } from "@/theme/ThemeContext";
import { AuthProvider } from "@/auth/AuthContext";
import { PortalAuthProvider } from "@/auth/PortalAuthContext";
import { Toaster } from "@/components/ui/sonner";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import PearyWidget from "@/components/PearyWidget";
import { CookieBanner } from "@/components/CookieBanner";
import { AnalyticsLoader } from "@/components/AnalyticsLoader";
import { CustomScriptsInjector } from "@/components/CustomScriptsInjector";
import { ParallaxBackground } from "@/components/ParallaxBackground";
import { StaffBanner } from "@/components/StaffBanner";
import Home from "@/pages/Home";
import About from "@/pages/About";
import Services from "@/pages/Services";
import Projects from "@/pages/Projects";
import Contact from "@/pages/Contact";
import KnowledgeBase from "@/pages/KnowledgeBase";
import KnowledgeBaseArticle from "@/pages/KnowledgeBaseArticle";
import Portal from "@/pages/Portal";
import PortalProfile from "@/pages/PortalProfile";
import ZohoCallback from "@/pages/ZohoCallback";
import ReviewInvitePage from "@/pages/ReviewInvitePage";
import PaymentSuccess from "@/pages/PaymentSuccess";
import ProjectDetail from "@/pages/ProjectDetail";
import TicketDetail from "@/pages/TicketDetail";
import TermsPage from "@/pages/TermsPage";
import PrivacyPage from "@/pages/PrivacyPage";
import PricingListPage from "@/pages/PricingListPage";
import DomainCheckPage from "@/pages/DomainCheckPage";
import VideoPriceSecretPage from "@/pages/VideoPriceSecretPage";
import PearlyPage from "@/pages/PearlyPage";
import ChangelogPage from "@/pages/ChangelogPage";
import AdminLogin from "@/pages/AdminLogin";
import ResetPasswordPage from "@/pages/ResetPasswordPage";
import AdminDashboard from "@/pages/AdminDashboard";
import MaintenancePage from "@/pages/MaintenancePage";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const ScrollToTop = () => {
  const { pathname } = useLocation();
  useEffect(() => { window.scrollTo({ top: 0, behavior: "instant" }); }, [pathname]);
  return null;
};

const useIsAdminRoute = () => {
  const { pathname } = useLocation();
  return pathname.startsWith("/admin");
};

// Cache of the last known gate state, so we can fail-closed on boot. Without it,
// a visitor sees the REAL site during the backend cold start (~90s on the Render
// free plan) before the poll reveals the site is "Binnenkort"/maintenance — i.e.
// the coming-soon page would leak. Only cached when the status is gated.
const STATUS_CACHE_KEY = "pb_site_status";
const readCachedStatus = () => {
  try {
    const raw = localStorage.getItem(STATUS_CACHE_KEY);
    if (!raw) return null;
    const { status } = JSON.parse(raw);
    if (status === "maintenance" || status === "coming_soon") return status;
  } catch { /* ignore */ }
  return null;
};
const writeCachedStatus = (status) => {
  try { localStorage.setItem(STATUS_CACHE_KEY, JSON.stringify({ status, t: Date.now() })); } catch { /* ignore */ }
};

// Public-facing maintenance / coming-soon gate.
// - Polls /api/site/maintenance every 60s so mode changes flip live.
// - NEVER blocks /admin/* or the Zoho OAuth callback (staff always work).
// - Any user with an admin token in localStorage is treated as staff and passes.
// - Preview overrides: ?preview=maintenance or ?preview=coming_soon force-render
//   the matching splash page (used by the Preview buttons in the CMS) even when
//   the site is live.
const useMaintenance = () => {
  const { pathname, search } = useLocation();
  const [state, setState] = useState(() => {
    // Fail-closed on boot: if we last knew the site was gated, show the splash
    // immediately instead of leaking the real site during a backend cold start.
    // The 60s poll corrects it the moment a fresh status arrives.
    const cached = typeof window !== "undefined" ? readCachedStatus() : null;
    if (cached) return { loaded: true, status: cached, config: null, peekValid: false };
    return { loaded: false, status: "live", config: null, peekValid: false };
  });
  const peekParam = new URLSearchParams(search).get("peek");
  // A ?peek=<token> sneak-peek link grants a time-limited view of the site even
  // while it's in "Binnenkort"/onderhoud. Persist the token so the session keeps
  // working across SPA navigation and reloads without needing the URL param.
  useEffect(() => {
    if (peekParam) {
      try { localStorage.setItem("pb_peek_token", peekParam); } catch { /* ignore */ }
    }
  }, [peekParam]);
  useEffect(() => {
    let alive = true;
    const fetchIt = async () => {
      let token = null;
      try { token = localStorage.getItem("pb_peek_token"); } catch { /* ignore */ }
      const q = token ? `?peek=${encodeURIComponent(token)}` : "";
      try {
        const r = await axios.get(`${API}/site/maintenance${q}`);
        if (alive) {
          const freshStatus = r.data?.site_status || "live";
          setState({ loaded: true, status: freshStatus, config: r.data, peekValid: !!r.data?.peek_valid });
          if (freshStatus === "maintenance" || freshStatus === "coming_soon") writeCachedStatus(freshStatus);
          else localStorage.removeItem(STATUS_CACHE_KEY);
        }
      } catch {
        if (alive) setState({ loaded: true, status: "live", config: null, peekValid: false });
      }
    };
    fetchIt();
    const iv = setInterval(fetchIt, 60000);
    return () => { alive = false; clearInterval(iv); };
  }, []);
  const previewParam = new URLSearchParams(search).get("preview");
  const isAdminRoute = pathname.startsWith("/admin") || pathname.startsWith("/oauth");
  const hasAdminToken = typeof window !== "undefined" && !!localStorage.getItem("pb_admin_token");
  // Explicit preview always wins so admins can eyeball the splash from the CMS.
  if (previewParam === "maintenance" || previewParam === "coming_soon") {
    return { ...state, blocked: true, forceMode: previewParam };
  }
  const blocked = state.status !== "live" && !isAdminRoute && !hasAdminToken && !state.peekValid;
  return { ...state, blocked, forceMode: null };
};

function Shell() {
  const isAdmin = useIsAdminRoute();
  const m = useMaintenance();
  if (m.loaded && m.blocked) {
    return <MaintenancePage config={m.config} forceMode={m.forceMode} />;
  }
  const siteStatus = m.loaded ? m.status : "live";
  return (
    <div className="min-h-screen flex flex-col relative">
      {!isAdmin && <StaffBanner siteStatus={siteStatus} />}
      {!isAdmin && <ParallaxBackground />}
      {!isAdmin && <Navbar />}
      <main className="flex-1">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/over-ons" element={<About />} />
          <Route path="/diensten" element={<Services />} />
          <Route path="/portfolio" element={<Projects />} />
          <Route path="/projecten" element={<Projects />} />
          <Route path="/contact" element={<Contact />} />
          <Route path="/kennisbank" element={<KnowledgeBase />} />
          <Route path="/knowledge-base" element={<KnowledgeBase />} />
          <Route path="/kennisbank/:id" element={<KnowledgeBaseArticle />} />
          <Route path="/knowledge-base/:id" element={<KnowledgeBaseArticle />} />
          <Route path="/portal" element={<Portal />} />
          <Route path="/portal/profile" element={<PortalProfile />} />
          <Route path="/portal/profiel" element={<PortalProfile />} />
          <Route path="/portal/project/:projectId" element={<ProjectDetail />} />
          <Route path="/portal/ticket/:ticketId" element={<TicketDetail />} />
          <Route path="/portal/betaling-gelukt" element={<PaymentSuccess />} />
          <Route path="/oauth/zoho/callback" element={<ZohoCallback />} />
          <Route path="/review" element={<ReviewInvitePage />} />
          <Route path="/voorwaarden" element={<TermsPage />} />
          <Route path="/terms" element={<TermsPage />} />
          <Route path="/privacybeleid" element={<PrivacyPage />} />
          <Route path="/privacy" element={<PrivacyPage />} />
          <Route path="/prijslijst" element={<PricingListPage />} />
          <Route path="/pricing" element={<PricingListPage />} />
          <Route path="/domeinen" element={<DomainCheckPage />} />
          <Route path="/domein" element={<DomainCheckPage />} />
          <Route path="/video-prijslijst" element={<VideoPriceSecretPage />} />
          <Route path="/video-fotografie-prijslijst" element={<VideoPriceSecretPage />} />
          <Route path="/pearly" element={<PearlyPage />} />
          <Route path="/changelog" element={<ChangelogPage />} />
          <Route path="/admin/login" element={<AdminLogin />} />
          <Route path="/admin/reset-password" element={<ResetPasswordPage />} />
          <Route path="/admin/*" element={<AdminDashboard />} />
          <Route path="*" element={<Home />} />
        </Routes>
      </main>
      {!isAdmin && <PearyWidget />}
      {!isAdmin && <Footer />}
      {!isAdmin && <CookieBanner />}
      <AnalyticsLoader />
      <CustomScriptsInjector />
    </div>
  );
}

function App() {
  // Op pearly.pearblue.nl draait de volledige Pearly-webapp (chat + RouteLLM/AVG).
  const isPearly =
    typeof window !== "undefined" &&
    (window.location.hostname === "pearly.pearblue.nl" ||
      new URLSearchParams(window.location.search).has("pearly"));

  return (
    <ThemeProvider>
      {isPearly ? (
        <PearlyApp />
      ) : (
        <LanguageProvider>
          <AuthProvider>
            <PortalAuthProvider>
              <BrowserRouter>
                <ScrollToTop />
                <Shell />
              </BrowserRouter>
              <Toaster position="top-right" richColors />
            </PortalAuthProvider>
          </AuthProvider>
        </LanguageProvider>
      )}
    </ThemeProvider>
  );
}

export default App;
