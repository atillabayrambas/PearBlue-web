## v0.8.7-Beta (2026-12-09)
- **AI als 4e dienst**: eigen tab (SERVICES + SERVICE_ICON + calculator-bucket + /4-veralgemeniseerd), Services-pagina AI-sectie, AI-prijsdata in seed + live DB geseed (categorie ai_agents + 6 items o.a. Pear Credits). 
- **Geheime video/foto-prijslijst**: `/video-prijslijst?key=vb-8f3c9d2a-7e41-4f5b` (VideoPriceSecretPage, noindex, niet in navigatie).

## v0.8.6-Beta (2026-12-09)
- **Prijslijst: Hosting & Domeinen = platte lijst, geen bestel/betaal-knoppen** (PricingListPage HostingSection). Prijzen incl. btw; registratie/admin via registrar-account, niet publieke checkout. Checkout-modal blijft als dode code (niet gerenderd).

## v0.8.5-Beta (2026-12-09)
- **Domein-check op OpenProvider-data** (i.p.v. RDAP): `/api/domains/check` → `/v1/domains/check` met reseller-account. Login OK (reseller 332604), status free/taken live. OPR_USERNAME/OPR_PASSWORD als env op Render, token 48u gecachet, RDAP = fallback.

## v0.8.4-Beta (2026-12-09)
- **Maandelijkse incasso voor domeinen**: klant kiest direct óf maandelijkse doorlopende SEPA-incasso (Stripe Subscription). Atilla betaalt registerkost jaarlijks vooruit → klant afschrijft maandelijks (jaarbedrag/12). `POST /api/domains/subscribe` + recurring price per TLD in `domain_subs`, webhook registreert betaald + subscription_id. Frontend: methode-keuze in DomainOrderModal. Voorbeeld .nl €0,58/mnd.

## v0.8.3-Beta (2026-12-09)
- **Domeinprijzen herzien op échte inkoop** (SIDN €4,38 / Openprovider Member), nu incl. btw en onder Strato: .nl €6,95, .de €6,95, .eu €7,95, .be €8,95, .com €14,95, .org €14,95, .net €15,95, .io €55. Marge ~20–30%. .info vervallen (verliesmaker). In DOMAIN_PRICES (domain_services.py) + DomainCheckPage "incl. btw" label + kaart op prijslijst.

## v0.8.2-Beta (2026-12-09)
- **Domein-checker pagina** `/domeinen`: live beschikbaarheid via registry RDAP (9 TLD's), termijnkeuze 1/2/5 jr, Stripe-betaling, `domain_orders`-collectie. Registratie kort na betaling (handmatig tot een registrar-reseller-API is gewired — dan automatisch). endpoint: `POST /api/domains/check`, `POST /api/domains/checkout`, `GET /api/domains/status/{id}` in backend/domain_services.py. Domeinen-kaart linkt ernaar.

## v0.8.1-Beta (2026-12-09)
- **Activatie-stap bij betaling**: "Betaal nu" opent eerst een modal met domein/subdomein + onderwerp + mailboxadressen (per plan). Details → `hosting_orders` + Stripe-metadata (`provision`). Checkout weigert (422) zonder activatiegegevens. Domeinen nog niet betaalbaar (TLD-keuzer later).

## v0.8.0-Beta (2026-12-09)
- **Zelfservice hosting-betalingen** (géén offerte): `POST /api/hosting/checkout` + `GET /api/hosting/status/{session_id}` in stripe_payments.py; Stripe Checkout Session (mode=payment, iDEAL+card), `hosting_orders`-collectie, webhook markeert betaald. Frontend: "Betaal nu"-knoppen op Simple/Webhosting/Mail/bundel in PricingListPage + success banner. Domeinen nog niet betaalbaar (TLD-keuzer volgt). Stripe-keys al op Render; controle of test/live mode.

## v0.7.9-Beta (2026-12-09)
- **Hosting & Domeinen sectie** op de prijslijst (PricingListPage.jsx): Simple Hosting €4,95/mnd, Classic Webhosting €5,95, Mail €2,95 (IMAP +€1), Domeinen vanaf €9,95/jaar, + bundel Simple+Mail −20% (€6,95/mnd). Prijzen = constanten in de component (makkelijk aanpasbaar); losse sectie om de 3-tabs-projectprijslijst niet te breken.

## v0.7.8-Beta (2026-12-09)
- **Sneak-peek links** (`backend/tests/test_sneak_peek.py`) — time-limited bypass of maintenance/coming-soon gate. Backend: `POST|GET|DELETE /api/admin/sneak-peek` + `/api/site/maintenance?peek=` returns `peek_valid`. Frontend: Engineering-tab SneakPeekCard, App.js gate opens on valid token (`localStorage.pb_peek_token`). Deployed via commit 1400291; version bumped here.

## Iteration 8 Notes (Feb 2026)

New features:
- **Reviews auto-invite** — background poller (15 min) + admin "Scan nu" button in CMS. When a Zoho Projects project is closed/completed/archived, emails the linked Zoho Books customer a bilingual (NL+EN) invite → `pearblue.nl/review?project=<name>`. Idempotent via `review_invites` collection.
- **Stripe iDEAL Betaal Nu** — every unpaid Zoho Books invoice in the portal has a "Betaal nu" button. Backend creates a Stripe Checkout Session with `payment_method_types=['ideal','card']`, EUR amount from Zoho. On success (webhook OR poll fallback) posts /books/v3/customerpayments to Zoho so the invoice flips to paid. `/portal/betaling-gelukt` success screen polls status every 2s.
- **Review Syndication (invite portion)** — success state on ReviewForm shows "Ook op Google / Trustpilot / Facebook" buttons via `REACT_APP_GOOGLE_PLACE_ID` / `REACT_APP_TRUSTPILOT_REVIEW_URL` / `REACT_APP_FACEBOOK_PAGE_URL` env vars. Hidden if unset.

Configuration set this iteration:
- Zoho IDs: `ZOHO_BOOKS_ORG_ID=20109165270`, `ZOHO_PROJECTS_PORTAL_ID=20118024653` (numeric — the slug "multibaydoteu" was rejected by Zoho Projects API), `ZOHO_DESK_ORG_ID=20118024663`.
- Stripe sandbox keys in .env (claimable sandbox `acct_1U1gXqLFZvKwzguc`, onboarding URL: https://dashboard.stripe.com/onboard_sandbox/YWNjdF8xVTFnWHFMRlp2S3d6Z3VjLDE3ODY3NjgzOTkv100V4vdnHj5).

Testing: iteration_8.json — 25/25 backend, 100% frontend.

## Prioritized Backlog (updated)
- **P1** — Real Stripe onboarding (claim sandbox at onboarding_url once ready for production).
- **P1** — Google Places API key + Place ID to activate Google review syndication (fetch + share button).
- **P1** — Trustpilot Business API key + review URL to activate Trustpilot syndication.
- **P2** — Facebook — Meta has closed the page-reviews API in 2026; only the "share" button will work, no server-side pull.
- **P2** — Extract review CRUD + Stripe helpers from `server.py` into `routers/` (file now 810 lines).
- **P2** — Rate-limit `POST /api/reviews` and `POST /api/portal/register`.
- **P2** — Pagination on `/api/reviews` and `/api/reviews/all`.
- **P2** — Attach `pearblue.nl` domain to Resend for deliverability.
- **P3** — Blog/news section + newsletter signup.

## v0.8.8-Beta (2026-12-09)
- **Peary AI-assistent (widget)**: zwevend 🍐-icoontje rechtsonder, overal op de site, chatgesprek overleeft herladen (localStorage). Vervangt de oude "Pear"-chatbot.
- **PearCredits-meter**: elke vraag kost 1 credit = 1 cent; prijs = 2x OpenRouter-kost (100% marge, vanuit usage.total_cost). Pot geseed (10000 credits = €100), balans zichtbaar in de widget.
- **Model**: OpenRouter deepseek-v4-flash-0731 (dezelfde als Hermes).
- **Escalatie → Discord**: kan Peary het niet zelf (heeft het rechten van Atilla nodig) → ticket naar kanaal sz-ladybarber met ping naar Atilla + gebruiker krijgt 90% van de credits terug.
- **Abuse-guard**: per-IP rate-limit (10 berichten/min) zodat de publieke widget-token het credits-pot niet leeg kan spammen.

## v0.8.9-Beta (2026-12-09)
- **Portfolio**: voorbeeld-projecten verwijderd (CMS live + statische seed + backend-seed allemaal opgeschoond); alleen **szbarber.nl** als echt PearBlue-project toegevoegd (echte homepage-screenshot als card). Categorie 'media', link naar szbarber.nl.

## v0.9.0-Beta (2026-12-10)
- **Pearly publiek** (PEARY_PUBLIC=1): de AI-widget staat nu óók op de publieke site (naast beheerders), als interactieve demo. Backend-gate schakelt mee (public = service-token + rate-limit; anders admin-JWT).
- **Sessie-bewerkingen (de leuke demo)**: vraag Pearly om donker thema of een accentkleur → hij past de stijl direct op de pagina toe via een tijdelijke <style>/dark-toggle. Bij verversen staat alles weer normaal (edit verdwijnt). Reset-knop + banner in de widget.
- **Pearly-infopagina** `/pearly`: complete uitleg met foto's (wat/hoe/Pear-Credits/escalatie + 90% refund/live-demo) + nav-link "Pearly 🍐".

## v0.9.1-Beta (2026-12-10)
- **Rename Peary → Pearly** overal op PearBlue (widget-label, chat-persoona, foutmeldingen) én de SZBarber-site (ze staan los).
- Vaste gratis fallback-keten + vangnet zodat "verberg/verwijder logo" altijd hide_logo oplevert; foutweergave in widget toont nu de échte melding.

## v0.9.2-Beta (2026-12-24)
- ~~Hero-tekst permanent → "Digitaal en snitchy"~~ **TERUGGEDRAAID** (fout: Pearly bewerkingen mogen NOOIT permanent). Pearly-eds zijn tijdelijk/lokaal in de sessie en vervallen bij verversen.
- **Pearly-widget**: fetch met 60s-timeout + échte foutmelding (fix "Failed to fetch").
- **Portfolio device-mockups**: website-projecten (met mockup-screenshots) tonen de site in desktop-, tablet- en mobiel-browserframe i.p.v. één volledige foto. SZ-project heeft nu 3 device-screenshots.

## v0.9.3-Beta (2026-12-24)
- **Pearly-pagina** (/pearly): "OpenRouter/100%-marge"-praat vervangen door neutrale uitleg + **model-per-land-kiezer** (🇺🇸🇪🇺🇨🇳🇬🇧 / lokaal, geen modelnamen) en een **Pearly/Pear-Credits-prijstabel**.
- Principe: nooit marge/inkoop aan klanten communiceren; alleen eerlijke prijs + waarde van Pear Credits.
