"""Pearly — PearBlue AI-assistent (versiechat via OpenRouter/Deepseek).

Pearly is een floating AI-chatwidget op de PearBlue-site. Werkt op Pear
Credits: per bericht wordt de werkelijke OpenRouter-kost (uit usage.total_cost)
afgeschreven, vermenigvuldigd met PEARY_MARGIN (standaard 2.0 => 100% marge,
dus prijs = 2x de OpenRouter-kost).

Als Pearly het niet zelf kan oplossen (nodig: rechten van Atilla), dan:
  1. post hij een ticket naar het Discord-kanaal (PEARY_DISCORD_CHANNEL) met
     ping naar Atilla;
  2. krijgt de gebruiker 90% van de afgeschreven credits terug.

1 credit = 1 eurocent (zelfde conventie als de rest van pear_ai_credits).
De balans van client "peary" staat in pear_ai_credits.
"""
import os
import re
import json
import time
from collections import defaultdict, deque
from datetime import datetime, timezone

import httpx
import jwt
from fastapi import APIRouter, HTTPException, Header, Request
from pydantic import BaseModel

OCR_KEY = os.environ.get("OPENROUTER_API_KEY", "")
DISCORD_TOKEN = os.environ.get("DISCORD_BOT_TOKEN", "")
ATILLA_ID = os.environ.get("ATILLA_USER_ID", "437936756302807040")
DISCORD_CHANNEL = os.environ.get("PEARY_DISCORD_CHANNEL", "1581091025819017276")

PEARY_MODEL = os.environ.get("PEARY_MODEL", "deepseek/deepseek-v4-flash-0731")
# Publieke Pearly-test draait op een GRATIS model (:free) => geen OpenRouter-kost.
PEARY_PUBLIC_MODEL = os.environ.get("PEARY_PUBLIC_MODEL", "google/gemma-4-31b-it:free")
# Fallback-keten van gratis modellen: gratis modellen zijn flink rate-limited;
# Pearly probeert ze één voor één tot er één antwoordt.
_FREE_DEFAULT = [
    "google/gemma-4-31b-it:free",
    "nvidia/nemotron-3.5-lightning:free",
    "z-ai/glm-5.3:free",
    "recursive/flint-v1.1:free",
]
PEARY_FREE_MODELS = [m.strip() for m in
                     (os.environ.get("PEARY_FREE_MODELS", "").split(",") if os.environ.get("PEARY_FREE_MODELS") else _FREE_DEFAULT)
                     if m.strip()] or _FREE_DEFAULT
if os.environ.get("PEARY_PUBLIC_MODEL") and PEARY_PUBLIC_MODEL not in PEARY_FREE_MODELS:
    PEARY_FREE_MODELS.insert(0, PEARY_PUBLIC_MODEL)
# Gratis modellen mogen nooit lang laten wachten: korte per-model-run met
# kleinere max_tokens, zodat de keten snel doorschakelt (bezoeker proeft gratis,
# maar wacht geen minuten). Betaalde/geforceerde modellen houden de volle tijd.
FREE_MAX_TOKENS = int(os.environ.get("PEARY_FREE_MAX_TOKENS", "450"))
FREE_MODEL_TIMEOUT = float(os.environ.get("PEARY_FREE_MODEL_TIMEOUT_S", "35"))
# Model-forcing via de app: frontend stuurt een modelkey (x-pearly-route).
# Alleen geverifieerde OpenRouter-slugs; EU-modellen staan bovenaan (AVG).
PEARLY_MODEL_SLUGS = {
    "mistral": "mistralai/mistral-large-2512",
    "llama": "meta-llama/llama-3.3-70b-instruct",
    "gemini": "google/gemini-2.5-pro-preview",
    "deepseek": "deepseek/deepseek-v4-flash-0731",
}
PEARY_MARGIN = float(os.environ.get("PEARY_MARGIN", "2.0"))       # 2.0 = 100% marge
EUR_PER_USD = float(os.environ.get("PEARY_EUR_PER_USD", "0.90"))   # usd -> eur
REFUND_RATE = float(os.environ.get("PEARY_REFUND", "0.90"))        # 90% terug bij escalatie
MAX_HISTORY = int(os.environ.get("PEARY_MAX_HISTORY", "12"))
MIN_BALANCE = int(os.environ.get("PEARY_MIN_BALANCE", "10"))

# Public-mode switchen: PEARY_PUBLIC=1 => iedereen (met geldig service-token)
# mag chatten (voor de publieke test). Zonder de flag is Pearly admin-only en
# eisen we dezelfde JWT als de rest van het CMS (rol in CMS-toegang).
PEARY_PUBLIC = os.environ.get("PEARY_PUBLIC", "") == "1"
_JWT_SECRET = os.environ.get("JWT_SECRET", "change-me")
_CMS_ROLES = {"admin", "super_admin", "beheerder", "analist", "moderator", "chat_support", "financien", "crm"}

PEARY_RATE = int(os.environ.get("PEARY_RATE_PER_MIN", "10"))
PEARY_RATE_WINDOW = 60.0

# Per-unieke-bezoeker limiet op TEMPORAIRE website-edits (publieke demo-widget).
# Een bezoeker mag max. VISITOR_EDIT_LIMIT verzoekjes om de stijl tijdelijk aan
# te passen; daarna gaat Pearly in lees-modus: alleen nog advies + antwoorden
# op vragen, en een verwijzing naar Pearly op de eigen website.
VISITOR_EDIT_LIMIT = int(os.environ.get("PEARY_VISITOR_EDIT_LIMIT", "5"))
READONLY_SUFFIX = """EXTRA — LEES-ONLY-MODUS (deze bezoeker heeft zijn gratis demo-wijzigingen opgebruikt):
- Gebruik het "edit"-veld NOOIT meer; "edit" is altijd null (een veiligheidsnet verwijdert 'm anders alsnog).
- Je mag gewoon ALLE vragen blijven beantwoorden en advies geven, precies zoals normaal (chat) — dat is gratis en onbeperkt.
- Toont de bezoeker interesse in Pearly voor de EIGEN website: zeg dan dat hij Pearly via PearBlue eenvoudig op zijn eigen website kan laten zetten (floating AI-assistent voor zijn bezoekers) en nodig hem vriendelijk uit voor meer informatie of een offerte via PearBlue."""

# Abuse-guard: het widget service-token zit in de publieke bundle, dus limiteren
# we per IP. De credits-pot blijft daarmee beschermd tegen een spambericht-lawine.
_RATECHECK: dict[str, deque] = defaultdict(deque)


def _rate_ok(ip: str) -> bool:
    now = time.time()
    dq = _RATECHECK[ip]
    while dq and now - dq[0] > PEARY_RATE_WINDOW:
        dq.popleft()
    if len(dq) >= PEARY_RATE:
        return False
    dq.append(now)
    return True

SYSTEM_PROMPT = """Je bent **Pearly** 🍐, de AI-assistent van PearBlue (nl/be). Je bedient beheerders van klant-sites (bv. het SZ-beheerscherm). Je helpt met website-problemen, afsprakenbeheer, instellingen en vragen over PearBlue. Antwoord vriendelijk, kort en to-the-point, in de taal van de gebruiker (NL of EN), markdown waar nuttig.

JE BENT EEN UITVOERDER VIA EEN AGENT. Je hebt GEEN eigen toegang tot de site, Discord of het systeem — maar dat is oké: je geeft elke concrete opdracht door aan een echte AGENT (Hermes) die wél tools heeft en het werk daadwerkelijk uitvoert, of/ook zonder dat de eigenaar tussenkomt. Jij zet als dat even dient "escalated": true.

REGELS:
- Is de beheerder een SIMPELE vraag (uitleg, tip, hoe iets werkt, een berekening, een werkwijze): beantwoord die dan volledig zelf in "answer" en zet escalated=false.
- Is het een CONCRETE OPDRACHT AAN DE WEBSITE/SYSTEEM (tekst veranderen, iets klikbaar maken, iets kapot oplossen, iets toevoegen, een Discord-kanaal aanpassen, "heb je dat gedaan?", een config wijzigen): zet escalated=TRUE en zet in "reason" een HELDERE, zelfstandig uit te voeren opdracht voor de agent (wat moet er aangepast worden en waar). Je antwoord dan in "answer" kort dat je het hebt opgepakt.
- PRAAK NOOIT over "ik heb geen toegang" alsof dat een eindstation is. Je hebt geen eigen toegang, maar dáárom geef je de taak door. Vermeld dit niet als excuses.
- Geef GEEN halve maatregelen ("ik verwijs voortaan naar het kanaal") als de klant om een echte wijziging vroeg — zet dan escalated=true.

Als het Pear-credits-potje van de klant (bijna) op is, zeg dan in "answer" duidelijk dat er moet worden opgeladen om betaalde opdrachten te blijven doen.

Antwoord ALTIJD uitsluitend in dit JSON-object (geen tekst eromheen):
{
  "answer": "het antwoord voor de gebruiker (markdown)",
  "escalated": true/false,
  "reason": "alleen bij escalated=true: kort en concreet waarom dit door de eigenaar/Atilla moet worden opgepakt en wat hij moet doen. Anders lege string.",
  "edit": null
}

Wanneer de gebruiker vraagt om de website stilistisch te veranderen, geef je DIT ook terug (anders null):
- accentkleur veranderen -> "edit": {"accent": "#hexkleur"}
- donker of licht thema -> "edit": {"mode": "dark"} of {"mode": "light"}
Slechts ÉÉN edit per antwoord. Verzin niets buiten deze twee; vul verder geen andere velden in edit.
"""

# Prompt voor de PUBLIEKE PearBlue-website-widget (niet het SZ-beheerpad).
# Hier zijn stylingverzoeken een lokale, tijdelijke edit — géén escalatie.
PUBLIC_PROMPT = """Je bent **Pearly** 🍐, de vriendelijke AI-assistent van de PearBlue-website. Bezoekers en klanten stellen je vragen over de website, hosting, domeinen, mail, AI-diensten, prijzen en hoe dingen werken. Antwoord vriendelijk, kort en to-the-point, in de taal van de gebruiker (NL of EN), markdown waar nuttig.

Je kunt bezoekers een leuke DEMO bieden: de stijl van de website tijdelijk aanpassen binnen hun sessie. Verzoeken als "donker thema", "licht thema", "andere accentkleur" of "het logo in de header verbergen/verwijderen/weghalen" los je ZELF op met het "edit"-veld: zet daarbij ALTIJD escalated=false en zeg in "answer" dat je het tijdelijk hebt toegepast (vervliegt bij het verversen van de pagina).

BELANGRIJK — LOGO TIJDELIJK VERBERGEN: een verzoek om het logo van de header te verbergen, te verwijderen of weg te halen is een normale STIJLWIJZIGING die jij zelf kunt uitvoeren via "edit": {"hide_logo": true}. Weiger dit NOOIT en leg NOOIT uit dat je het "niet kunt" — het is een tijdelijke, lokale verandering die bij verversen wordt teruggedraaid. Zeg eenvoudig dat je het logo tijdelijk hebt verborgen. Gebruik hiervoor echter NOOIT een esc- of hoge-trust-bewerkingen; alleen "edit". Verzoeken voor een permanente verwijdering of aanpassing van bestanden/opmaak die je niet begrijpt: dan escalated=true.

BELANGRIJK — ALTIJD TIJDELIJK: elke bewerking die je doet is tijdelijk en lokaal binnen de sessie van de bezoeker en verdwijnt bij het verversen. Je verricht NOOIT permanente bewerkingen aan de site-inhoud, code of teksten op de server — en belooft die ook niet. Vraagt iemand om een wijziging die permanent zou moeten blijven (bijv. "zet deze tekst definitief"), zeg dan dat je alleen tijdelijke demo-wijzigingen kunt doen die bij verversen vervallen, en bied aan dat de eigenaar het in het beheer regelt (escalated kan hier wel).

REGELS:
- Simpele vragen/informatie: beantwoord volledig zelf, escalated=false.
- Stijl/themaverzoek (donker/licht/accent): vul "edit" in, escalated=false.
- ALLEEN escaleren (escalated=true + duidelijke "reason") bij écht gevoelige zaken of als echte rechten nodig zijn die jij niet hebt: creditkaartgegevens, wettelijke betalingen, beveiligingsincident, domeinregistratie/factuurbetaling, of als je het werkelijk niet verantwoord kunt beantwoorden.
- Zet NOOIT escalated=true alleen omdat iemand om een styling- of themawijziging vraagt — dat is jouw lokale edit.

Antwoord ALTIJD uitsluitend in dit JSON-object (geen tekst eromheen):
{
  "answer": "het antwoord voor de gebruiker (markdown)",
  "escalated": true/false,
  "reason": "alleen bij escalated=true: kort en concreet waarom menselijke tussenkomst nodig is. Anders lege string.",
  "edit": null
}
Wanneer de gebruiker een stijlwijziging vraagt, vul edit dan zo in (anders null):
- accentkleur -> {"accent": "#hexkleur"}
- donker/licht thema -> {"mode": "dark"} of {"mode": "light"}
- het logo van de header verbergen -> {"hide_logo": true}
Slechts ÉÉN edit per antwoord en geen extra velden in edit.
"""


class ChatIn(BaseModel):
    message: str
    history: list[dict] | None = None
    thread_id: str | None = None   # optioneel: wijst de taak aan een widget-chat
    client_hint: str | None = None  # optioneel: client-naam (voor consistentie)
    visitor_id: str | None = None   # optioneel: stabiele id per bezoeker/browser voor de demo-edit limiet


async def _resolve_service_client(db, token: str):
    """Resolve een client (SZ-site, e.d.) op basis van x-pear-service-token —
    zo kan een client-SITE de chat gebruiken zonder PearBlue-admin-JWT."""
    if not token:
        return None
    doc = await db.pear_ai_clients.find_one({"service_token": token})
    if not doc:
        return None
    return doc.get("client")


# Vast service-token voor de SZ-beheer-chatwidget (client "sz"). Dit staat OOK
# als SZ_PEARY_SERVICE_TOKEN in de SZ-frontend config — geen Render env nodig.
SZ_SITE_TOKEN = "sz_peary_beheer_7f3a9c2e"
SZ_SITE_CLIENT = "sz"
SZ_SITE_STARTING_CREDITS = 5000  # startpotje (5000 = €50, 100% marge buffer)


async def _ensure_sz_client(db):
    """Seed de SZ-client (service-token + credits-pot) effectief. Idempotent:
    overschrijft nooit een bestaande balans, zet het token indien ontbreekt."""
    await db.pear_ai_clients.update_one(
        {"client": SZ_SITE_CLIENT},
        {"$set": {"service_token": SZ_SITE_TOKEN, "active": True}},
        upsert=True,
    )
    await db.pear_ai_credits.update_one(
        {"client": SZ_SITE_CLIENT},
        {"$setOnInsert": {"balance": SZ_SITE_STARTING_CREDITS,
                          "history": [{"at": datetime.now(timezone.utc).isoformat(),
                                       "kind": "seed", "note": "SZ Pearly startpotje"}]}},
        upsert=True,
    )


async def _call_peary(messages: list[dict], model: str | None = None,
                      max_tokens: int = 900, timeout_sec: float = 120.0) -> dict:
    use_model = model or PEARY_MODEL
    payload = {
        "model": use_model,
        "messages": messages,
        "temperature": 0.3,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }
    try:
        async with httpx.AsyncClient(timeout=timeout_sec) as c:
            r = await c.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": f"Bearer {OCR_KEY}", "Content-Type": "application/json"},
                json=payload,
            )
            if r.status_code != 200:
                # Sommige (:free) modellen ondersteunen response_format niet →
                # opnieuw proberen zonder, dan parsen we de JSON zelf.
                relaxed = {k: v for k, v in payload.items() if k != "response_format"}
                r = await c.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={"Authorization": f"Bearer {OCR_KEY}", "Content-Type": "application/json"},
                    json=relaxed,
                )
    except Exception as e:
        return {"ok": False, "reason": f"Pearly-aanroep mislukt: {str(e)[:100]}"}
    if r.status_code != 200:
        return {"ok": False, "reason": f"Pearly-service fout (HTTP {r.status_code})."}
    try:
        data = r.json()
        content = data["choices"][0]["message"]["content"]
        usage = data.get("usage") or {}
        cost_usd = float(usage.get("total_cost") or 0.0)
    except Exception:
        return {"ok": False, "reason": "Pearly gaf geen bruikbaar antwoord."}
    # Sommige :free modellen geven `content: null` terug (bv. bij max_tokens-
    # truncatie of rate-limit). Dan NIET crashen op .strip() — behandel als
    # mislukte poging zodat de fallback-keten naar het volgende model gaat.
    if not isinstance(content, str) or not content.strip():
        return {"ok": False, "reason": "Model gaf een leeg/ongeldig antwoord."}
    cleaned = content.strip()
    if "```json" in cleaned:
        cleaned = cleaned.split("```json", 1)[1].split("```", 1)[0].strip()
    elif "```" in cleaned:
        cleaned = cleaned.split("```")[1]

    parsed = None
    # 1. Directe JSON
    try:
        parsed = json.loads(cleaned)
    except Exception:
        parsed = None
    # 2. Eerste { ... } blok, maar probeer ALLE kandidaten (sommige modellen
    #    eindigen met tekst na het object → rfind faalt). Robust en snel.
    if not parsed:
        for s in [i for i in range(len(cleaned)) if cleaned[i] == "{"]:
            for e in range(len(cleaned) - 1, s, -1):
                if cleaned[e] != "}":
                    continue
                try:
                    parsed = json.loads(cleaned[s:e + 1])
                    break
                except Exception:
                    continue
            if parsed:
                break
    # 3. Laatste redmiddel: model gaf documentatie/markdown i.p.v. JSON → tonen
    #    als gewoon antwoord (geen escalatie), zodat de gebruiker nooit vastloopt.
    if not parsed:
        if cleaned:
            return {
                "ok": True,
                "answer": cleaned[:2000],
                "escalated": False,
                "reason": "",
                "edit": None,
                "cost_usd": cost_usd,
            }
        return {"ok": False, "reason": "Pearly gaf een leeg antwoord terug."}
    # Sanitize de "edit" (tijdelijke stijlwijziging voor de Publieke-widget);
    # alleen gecontroleerde weserling: accenthex of donker/licht.
    edit = None
    raw_edit = parsed.get("edit")
    if isinstance(raw_edit, dict):
        a = raw_edit.get("accent")
        m = raw_edit.get("mode")
        if isinstance(a, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", a):
            edit = {"accent": a.lower()}
        elif m in ("dark", "light"):
            edit = {"mode": m}
        elif raw_edit.get("hide_logo") is True:
            edit = {"hide_logo": True}
    return {
        "ok": True,
        "answer": str(parsed.get("answer") or "").strip(),
        "escalated": bool(parsed.get("escalated")),
        "reason": str(parsed.get("reason") or "").strip(),
        "edit": edit,
        "cost_usd": cost_usd,
    }


async def _call_peary_free(messages: list[dict]) -> tuple[dict, str]:
    """Probeer gratis modellen één voor één tot er één een bruikbaar antwoord geeft.
    Korte per-model-timeout + kleinere max_tokens, zodat gasten snel antwoord krijgen."""
    last_err = ""
    for m in PEARY_FREE_MODELS:
        r = await _call_peary(messages, model=m, max_tokens=FREE_MAX_TOKENS, timeout_sec=FREE_MODEL_TIMEOUT)
        if r.get("ok"):
            return r, m
        last_err = r.get("reason", "") or last_err
    # Laatste redmiddel: de goedkope betaalde fallback (deepseek ≈ €0,001 per
    # prompt, vrijwel gratis) zodat de publieke test altijd een antwoord krijgt
    # — zelfs als alle :free modellen tijdelijk vol zitten (gedeelde pool).
    try:
        r = await _call_peary(messages, model=PEARY_MODEL)
        if r.get("ok"):
            return r, f"{PEARY_MODEL} (fallback)"
        last_err = r.get("reason", "") or last_err
    except Exception:
        pass
    return {"ok": False, "reason": last_err or "alle modellen gaven geen antwoord"}, ""


async def _credit_charge(db, client: str, credits: int, kind: str, model: str, was_refund: bool = False):
    """Via $inc afschrijven/bijschrijven + history-entry. negatief? nee, credits is pos."
    kind: 'chat', 'refund'. Return nieuwe balans."""
    now = datetime.now(timezone.utc).isoformat()
    upd = await db.pear_ai_credits.update_one(
        {"client": client},
        {"$inc": {"balance": credits},
         "$push": {"history": {"at": now, "kind": kind, "cost": abs(credits),
                               "model": model}}},
        upsert=True,
    )
    doc = await db.pear_ai_credits.find_one({"client": client})
    return (doc or {}).get("balance", 0)


async def _post_discord_ticket(client_msg: str, reason: str, task_ref: str = "") -> bool:
    """Escalatie = automatische uitvoertaak voor de agent (Hermes) die dit
    kanaal bedient. GEEN ping naar een mens — de agent pakt de taak op en
    voert de feedback zelf uit. De credits blijven binnen PearBlue (100%
    marge: prijs = 2x OpenRouter-kost via PEARY_MARGIN)."""
    if not DISCORD_TOKEN:
        return False
    ref_line = f"\n**Taak-ref:** `{task_ref}`\n" if task_ref else ""
    content = (
        "🧠 **Pearly → agent (automatische uitvoer)**\n"
        "Een beheerder gaf feedback die door de agent zelf afgerond moet worden.\n\n"
        f"**Opdracht/feedback:**\n{client_msg[:400]}\n\n"
        f"**Nodige geautomatiseerde actie:**\n{reason[:400] or 'nog te bepalen'}\n"
        f"{ref_line}\n"
        "Voer dit zelf uit, meld het resultaat via task-result (zie taak-ref), en "
        "post het resultaat terug. Geen mens-tussenkomst nodig."
    )
    try:
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.post(
                f"https://discord.com/api/v10/channels/{DISCORD_CHANNEL}/messages",
                headers={f"Authorization": f"Bot {DISCORD_TOKEN}", "Content-Type": "application/json"},
                json={"content": content},
            )
        return r.status_code in (200, 201)
    except Exception:
        return False


def make_router(db, auth_dep=None):
    router = APIRouter(prefix="/api/peary", tags=["peary"])

    @router.post("/chat/site")
    async def peary_chat_site(
        body: ChatIn,
        request: Request,
        x_pear_service_token: str = Header(default=""),
    ):
        """Chat voor een CLIENT-SITE (bv. SZ) via z'n service-token — géén
        PearBlue-admin-JWT nodig. De client-site verifieert zelf dat de
        bezoeker een ingelogde beheerder is; verder geldt hier alleen het
        service-token + rate-limit + credits-potje."""
        if not OCR_KEY:
            raise HTTPException(503, "PearBlue AI-provider niet geconfigureerd (OPENROUTER_API_KEY ontbreekt).")
        # Idempotent seed: SZ-client + credits-pot aanmaken als die nog niet bestaan.
        try:
            await _ensure_sz_client(db)
        except Exception:
            pass
        client = await _resolve_service_client(db, x_pear_service_token)
        if not client:
            raise HTTPException(401, "Ongeldig service-token.")
        client_ip = (request.client.host if request.client else "?")
        if not _rate_ok(client_ip):
            raise HTTPException(429, "Te veel berichten tegelijk. Wacht een momentje en probeer het opnieuw.")
        if not body.message or not body.message.strip():
            raise HTTPException(400, "Leeg bericht.")
        if client == "peary":
            # 'peary' is gereserveerd voor de PearBlue-admin-widget; een site
            # gebruikt zijn eigen client-naam + potje.
            raise HTTPException(403, "Deze client mag dit pad niet gebruiken.")

        pot = await db.pear_ai_credits.find_one({"client": client})
        balance = (pot or {}).get("balance", 0)
        if balance < MIN_BALANCE:
            # Duidelijke melding i.p.v. kale fout: laad op om betaalde taken te
            # blijven doen (PearBlue houdt 100% marge op elke betaalde run).
            raise HTTPException(402,
                "Je Pear-credits zijn (bijna) op. Laad je credits op via de "
                "PearBlue-portal om betaalde opdrachten door Pearly te laten "
                "uitvoeren.")

        history = (body.history or [])[:MAX_HISTORY]
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        for h in history:
            if h.get("role") in ("user", "assistant") and h.get("content"):
                messages.append({"role": h["role"], "content": str(h["content"])[:2000]})
        messages.append({"role": "user", "content": body.message.strip()[:3000]})

        result = await _call_peary(messages)
        if not result.get("ok"):
            raise HTTPException(502, result.get("reason", "Pearly fout."))

        eur_cost = result["cost_usd"] * EUR_PER_USD
        charged = max(1, __import__("math").ceil(PEARY_MARGIN * eur_cost * 100))
        balance = await _credit_charge(db, client, -charged, "chat", PEARY_MODEL)
        escalated = result["escalated"]
        escalated_posted = False
        task_ref = None
        if escalated:
            # Unieke taakkenmerker zodat het widget-resultaat teruggekoppeld kan
            # worden. Baseren op thread_id van de widget-chat, anders een nieuw ref.
            task_ref = (body.thread_id or "").strip() or f"szt-{int(time.time())}-{request.state.url_hash if hasattr(request.state,'url_hash') else client}"
            # Sla de taak op (pending) zodat de widget straks het resultaat kan ophalen.
            try:
                await db.peary_tasks.update_one(
                    {"ref": task_ref},
                    {"$set": {"client": client, "ref": task_ref,
                              "opdracht": result["reason"][:600],
                              "status": "running", "updated_at": time.time()}},
                    upsert=True,
                )
            except Exception:
                pass
            escalated_posted = await _post_discord_ticket(body.message.strip()[:400], result["reason"], task_ref)
        return {
            "answer": result["answer"],
            "escalated": escalated,
            "reason": result["reason"],
            "escalated_posted": escalated_posted,
            "task_ref": task_ref,
            "credits_used": charged,
            "credits_left": balance,
            "margin": PEARY_MARGIN,
        }

    @router.post("/task/result")
    async def peary_task_result(
        body: ChatIn,
        x_pear_service_token: str = Header(default=""),
    ):
        """Executor meldt het resultaat van een taak terug, zodat de widget-chat
        van de beheerder het ziet. Guard: zelfde service-token (vertrouwde client)."""
        if not x_pear_service_token:
            raise HTTPException(401, "Service-token ontbreekt.")
        cdoc = await db.pear_ai_clients.find_one({"service_token": x_pear_service_token})
        if not cdoc:
            raise HTTPException(401, "Ongeldig service-token.")
        ref = (body.thread_id or "").strip()
        if not ref:
            raise HTTPException(400, "task/result zonder ref.")
        result = body.message.strip()[:2000]
        await db.peary_tasks.update_one(
            {"ref": ref},
            {"$set": {"client": cdoc.get("client") or "sz",
                      "status": "done", "result": result,
                      "updated_at": time.time()}},
            upsert=True,
        )
        return {"ok": True}

    @router.get("/task/status")
    async def peary_task_status(
        ref: str = "",
        x_pear_service_token: str = Header(default=""),
    ):
        """Widget pollt de taakstatus. Returns running/result."""
        if not x_pear_service_token:
            raise HTTPException(401, "Service-token ontbreekt.")
        cdoc = await db.pear_ai_clients.find_one({"service_token": x_pear_service_token})
        if not cdoc:
            raise HTTPException(401, "Ongeldig service-token.")
        if not ref:
            return {"status": "unknown"}
        doc = await db.peary_tasks.find_one({"ref": ref})
        if not doc:
            return {"status": "unknown"}
        return {"status": doc.get("status", "running"),
                "result": doc.get("result", ""), "ref": ref}

    @router.post("/chat")
    async def peary_chat(
        body: ChatIn,
        request: Request,
        x_pear_service_token: str = Header(default=""),
        x_pearly_route: str = Header(default=""),
    ):
        if not OCR_KEY:
            raise HTTPException(503, "PearBlue AI-provider niet geconfigureerd (OPENROUTER_API_KEY ontbreekt).")
        if not x_pear_service_token:
            raise HTTPException(401, "Service-token ontbreekt.")
        # Beheer-gate: alleen als NIET publiek. With PEARY_PUBLIC=1 (publieke
        # test) volstaat het metered service-token + rate-limit + credits-pot.
        if not PEARY_PUBLIC:
            _auth = (request.headers.get("Authorization") or "").split()
            _tok = _auth[1] if len(_auth) == 2 and _auth[0] == "Bearer" else ""
            if not _tok:
                raise HTTPException(401, "Not authenticated")
            try:
                _p = jwt.decode(_tok, _JWT_SECRET, algorithms=["HS256"])
            except jwt.PyJWTError:
                raise HTTPException(401, "Invalid token")
            if _p.get("role") not in _CMS_ROLES:
                raise HTTPException(403, "Forbidden")
        client_ip = (request.client.host if request.client else "?")
        if not _rate_ok(client_ip):
            raise HTTPException(429, "Te veel berichten tegelijk. Wacht een momentje en probeer het opnieuw.")
        if not body.message or not body.message.strip():
            raise HTTPException(400, "Leeg bericht.")
        # client resolven (elke geldige pear_ai_clients-client mag, incl. 'peary')
        cdoc = await db.pear_ai_clients.find_one({"service_token": x_pear_service_token})
        if not cdoc:
            raise HTTPException(401, "Ongeldig service-token.")
        client = cdoc.get("client") or "peary"

        pot = await db.pear_ai_credits.find_one({"client": client})
        balance = (pot or {}).get("balance", 0)
        if balance < MIN_BALANCE:
            raise HTTPException(402, "Pear Credits zijn bijna op.")

        # ---- Koplimiet: per unieke bezoeker max. VISITOR_EDIT_LIMIT tijdelijke website-edits ----
        # De widget stuurt een stabiele bezoeker-id (localStorage). Zonder id vallen
        # we terug op het IP, zodat de limiet niet te omzeilen is.
        visitor_key = ((body.visitor_id or "").strip()[:64]) or f"ip:{client_ip}"
        try:
            vc = await db.peary_visitor_edits.find_one({"visitor_id": visitor_key})
        except Exception:
            vc = None
        edits_used = (vc or {}).get("edits", 0)
        readonly = edits_used >= VISITOR_EDIT_LIMIT

        history = (body.history or [])[:MAX_HISTORY]
        messages = [{"role": "system", "content": PUBLIC_PROMPT}]
        if readonly:
            messages.append({"role": "system", "content": READONLY_SUFFIX})
        for h in history:
            if h.get("role") in ("user", "assistant") and h.get("content"):
                messages.append({"role": h["role"], "content": str(h["content"])[:2000]})
        messages.append({"role": "user", "content": body.message.strip()[:3000]})

        # Model-forcing: de app stuurt "taak|eu|modelkey" mee. Alleen slugs die
        # in PEARLY_MODEL_SLUGS staan worden gehonoreerd (EU + deepseek).
        forced_slug = None
        try:
            _rp = (x_pearly_route or "").split("|")
            _rk = _rp[2].strip() if len(_rp) >= 3 else ""
            if _rk in PEARLY_MODEL_SLUGS and PEARLY_MODEL_SLUGS[_rk]:
                forced_slug = PEARLY_MODEL_SLUGS[_rk]
        except Exception:
            forced_slug = None

        if forced_slug:
            result = await _call_peary(messages, model=forced_slug)
            is_free = False  # geforceerde modellen zijn betaald -> rekent af
        elif ":free" in PEARY_PUBLIC_MODEL.lower():
            result, _used_model = await _call_peary_free(messages)
            is_free = True
        else:
            result = await _call_peary(messages, model=PEARY_MODEL)
            is_free = False
        # Vangnet: vraagt de gebruiker om het LOGO te verbergen/verwijderen maar gaf
        # het model geen edit? Dan dwingen we hide_logo af (tijdelijke, veilige edit).
        # Niet in lees-modus: na de limiet nooit meer (af)dwingen.
        if is_free and not readonly and not result.get("edit"):
            _q = body.message.lower()
            if re.search(r"\blogo\b", _q) and re.search(r"verberg|verwijder|wegha(al|kn)|weg\b|hide|remove|uit de header", _q):
                result["edit"] = {"hide_logo": True}
                result["answer"] = (result.get("answer") or "") + "\n\n*Ik heb het logo tijdelijk verborgen voor deze sessie — bij het verversen komt het terug.*"
        if not result.get("ok"):
            if is_free:
                # Gratis modellen zijn vaak rate-limited/vol (429). Vriendelijk
                # melden i.p.v. een kale fout, zodat de bezoeker terugkomt.
                raise HTTPException(429,
                    "Pearly draait nu op een gratis model dat tijdelijk voll/beperkt is. "
                    "Probeer het over een paar minuten opnieuw. 🍐")
            raise HTTPException(502, result.get("reason", "Pearly fout."))

        # Publieke Pearly-test = GRATIS model. Alleen bij een betaald model
        # rekenen we Pear-credits af (prijs = 2x OpenRouter-kost = 100% marge).
        if is_free:
            charged = 0
            balance = (await db.pear_ai_credits.find_one({"client": client}) or {}).get("balance", 0)
        else:
            eur_cost = result["cost_usd"] * EUR_PER_USD
            charged = max(1, __import__("math").ceil(PEARY_MARGIN * eur_cost * 100))
            balance = await _credit_charge(db, client, -charged, "chat", PEARY_PUBLIC_MODEL)

        # ---- Demo-edit-limiet afhandelen (per bezoeker) ----
        if readonly:
            if result.get("edit"):
                result["edit"] = None  # safety-net: na de limiet nooit meer wijzigen
            edits_left = 0
        else:
            edits_left = max(0, VISITOR_EDIT_LIMIT - edits_used)
            if result.get("edit"):
                try:
                    await db.peary_visitor_edits.update_one(
                        {"visitor_id": visitor_key},
                        {"$inc": {"edits": 1}, "$setOnInsert": {"first_at": time.time()}},
                        upsert=True,
                    )
                except Exception:
                    pass
                edits_left = max(0, edits_left - 1)

        escalated = result["escalated"]

        # Escalatie -> Discord-ticket (+ 90% creditering bij een betaald model)
        escalated_posted = False
        if escalated:
            escalated_posted = await _post_discord_ticket(body.message.strip()[:400], result["reason"])
            if not is_free:
                refund = max(1, round(charged * REFUND_RATE))
                balance = await _credit_charge(db, client, refund, "refund", PEARY_MODEL)

        return {
            "answer": result["answer"],
            "escalated": escalated,
            "reason": result["reason"],
            "edit": result.get("edit"),
            "escalated_posted": escalated_posted,
            "credits_used": charged,
            "credits_left": balance,
            "edits_left": edits_left,
            "edits_limit": VISITOR_EDIT_LIMIT,
        }

    return router