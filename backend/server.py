from fastapi import FastAPI, APIRouter, HTTPException, Depends, Request, status, UploadFile, File, Query
from fastapi.responses import Response
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
import asyncio
import time
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import List, Optional, Dict, Any
import uuid
import secrets
import base64
import httpx
import html as _html
import re as _re
from datetime import datetime, timezone, timedelta
from pathlib import Path as _Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

import bcrypt
import jwt
import resend
from collections import defaultdict
from starlette.middleware.sessions import SessionMiddleware
from emergentintegrations.llm.chat import LlmChat, UserMessage
from zoho_portal import make_router as make_zoho_router
from review_invites import scan_now as review_scan_now, start_background_poller as review_poller
from imap_parser import sync_all as imap_sync_all, start_background_poller as imap_poller
from stripe_payments import make_router as make_stripe_router
from domain_services import make_domain_router
from hero_uploads import make_router as make_hero_uploads_router
from ai_provider import make_router as make_ai_provider_router
from peary_chat import make_router as make_peary_router
from cryptography.fernet import Fernet, InvalidToken

# Single source of truth for the running app version. Displayed in footer, CMS
# sidebar, changelog and the maintenance/coming-soon page. Bump on release.
APP_VERSION = os.environ.get("APP_VERSION", "0.8.8-Beta")

# Fernet cipher for encrypting integration secrets (Brevo API key, IMAP passwords)
# Uses TOKEN_ENCRYPTION_KEY from env (already used by zoho_portal/stripe_payments)
_ENC_KEY_RAW = os.environ.get("TOKEN_ENCRYPTION_KEY", "").encode()
_secret_cipher = Fernet(_ENC_KEY_RAW) if _ENC_KEY_RAW else None

def enc_secret(plaintext: str) -> str:
    """Encrypt a secret at rest. Returns 'enc:<token>' or raw if cipher unavailable."""
    if not plaintext:
        return ""
    if _secret_cipher is None:
        return plaintext  # fallback for local dev without key
    return "enc:" + _secret_cipher.encrypt(plaintext.encode()).decode()

def dec_secret(stored: str) -> str:
    """Decrypt a secret written with enc_secret. Returns plaintext or empty string on failure."""
    if not stored:
        return ""
    if not stored.startswith("enc:"):
        return stored  # legacy plaintext
    if _secret_cipher is None:
        return ""
    try:
        return _secret_cipher.decrypt(stored[4:].encode()).decode()
    except InvalidToken:
        return ""

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Resend configuration
RESEND_API_KEY = os.environ.get('RESEND_API_KEY', '')
SENDER_EMAIL = os.environ.get('SENDER_EMAIL', 'onboarding@resend.dev')
CONTACT_RECIPIENT_EMAIL = os.environ.get('CONTACT_RECIPIENT_EMAIL', 'info@pearblue.nl')
if RESEND_API_KEY:
    resend.api_key = RESEND_API_KEY

# Auth configuration
JWT_SECRET = os.environ.get('JWT_SECRET', 'change-me')
JWT_ALG = 'HS256'
JWT_EXP_MINUTES = 60 * 24 * 7  # 7 days
ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL', 'admin@pearblue.nl').lower().strip()
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'admin123')

# LLM configuration
EMERGENT_LLM_KEY = os.environ.get('EMERGENT_LLM_KEY', '')
CHAT_RATE_LIMIT_PER_HOUR = int(os.environ.get('CHAT_RATE_LIMIT_PER_HOUR', '20'))

# In-memory chat rate-limit store: ip -> list[datetime]
_chat_rate_store: dict = defaultdict(list)
_register_rate_store: dict = defaultdict(list)

app = FastAPI(title="PearBlue API")
api_router = APIRouter(prefix="/api")
security = HTTPBearer(auto_error=False)


# ---------- Models ----------
# Split into /app/backend/models.py (iteration 43 modularization Phase 1).
# server.py continues to reference these names unchanged.
from models import (  # noqa: E402
    new_ticket_ref as _new_ticket_ref,
    ContactMessage,
    ContactCreate,
    QuoteRequest,
    QuoteCreate,
    Project,
    ProjectCreate,
    LoginRequest,
    LoginResponse,
    ChatRequest,
    ChatResponse,
    SiteSettings,
    SiteSettingsUpdate,
    SneakPeekCreate,
    PortalRegistration,
    PortalRegistrationCreate,
    RegistrationReview,
    Review,
    ReviewCreate,
    ReviewUpdate,
    RoadmapItem,
    RoadmapItemCreate,
    RoadmapItemUpdate,
    PricingItem,
    PricingItemCreate,
    PricingItemUpdate,
    PricingVolumeTier,
    PricingCategory,
    PricingCategoryCreate,
    PricingCategoryUpdate,
)


# ---------- Auth helpers ----------
def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def create_access_token(email: str, role: str = "admin") -> str:
    payload = {
        "sub": email,
        "role": role,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=JWT_EXP_MINUTES),
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)


async def require_admin(creds: Optional[HTTPAuthorizationCredentials] = Depends(security)) -> dict:
    if creds is None or not creds.credentials:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(creds.credentials, JWT_SECRET, algorithms=[JWT_ALG])
        role = payload.get("role")
        if role not in ROLES_WITH_CMS_ACCESS:
            raise HTTPException(status_code=403, detail="Forbidden")
        return {"email": payload.get("sub"), "role": role}
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")


# --- Role model (6 roles) ---
ROLE_SUPER_ADMIN = "super_admin"
ROLE_BEHEERDER = "beheerder"
ROLE_ANALIST = "analist"
ROLE_MODERATOR = "moderator"
ROLE_CHAT_SUPPORT = "chat_support"
ROLE_FINANCIEN = "financien"
ROLE_CRM = "crm"
ROLE_GEBRUIKER = "gebruiker"

ALL_ROLES = [ROLE_SUPER_ADMIN, ROLE_BEHEERDER, ROLE_ANALIST, ROLE_MODERATOR, ROLE_CHAT_SUPPORT, ROLE_FINANCIEN, ROLE_CRM, ROLE_GEBRUIKER]
ROLES_WITH_CMS_ACCESS = {"admin", ROLE_SUPER_ADMIN, ROLE_BEHEERDER, ROLE_ANALIST, ROLE_MODERATOR, ROLE_CHAT_SUPPORT, ROLE_FINANCIEN, ROLE_CRM}

ROLE_PERMS = {
    ROLE_SUPER_ADMIN: {"users", "roles", "secrets", "scripts", "content", "reviews", "analytics", "chat", "tickets", "portfolio", "settings", "messages", "cybersecurity", "feedback", "changelog", "mailmarketing", "financials"},
    "admin": {"users", "roles", "secrets", "scripts", "content", "reviews", "analytics", "chat", "tickets", "portfolio", "settings", "messages", "cybersecurity", "feedback", "changelog", "mailmarketing", "financials"},
    ROLE_BEHEERDER: {"users", "content", "reviews", "analytics", "chat", "tickets", "portfolio", "messages", "cybersecurity", "feedback", "changelog", "mailmarketing", "financials"},
    ROLE_ANALIST: {"analytics", "cybersecurity"},
    ROLE_MODERATOR: {"content", "portfolio", "reviews", "messages", "feedback"},
    ROLE_CHAT_SUPPORT: {"chat", "tickets", "messages"},
    ROLE_FINANCIEN: {"financials", "analytics"},
    ROLE_CRM: {"users", "chat", "tickets", "messages", "feedback", "reviews"},
    ROLE_GEBRUIKER: set(),
}


def require_permission(perm: str):
    async def _check(current=Depends(require_admin)):
        role = current.get("role")
        if perm not in ROLE_PERMS.get(role, set()):
            raise HTTPException(status_code=403, detail=f"Missing permission: {perm}")
        return current
    return _check


async def _log_activity(actor_email: str, action: str, target: Optional[str] = None, meta: Optional[dict] = None):
    await db.activity_log.insert_one({
        "actor_email": actor_email,
        "action": action,
        "target": target,
        "meta": meta or {},
        "created_at": datetime.now(timezone.utc).isoformat(),
    })


async def seed_admin():
    existing = await db.admins.find_one({"email": ADMIN_EMAIL})
    hashed = hash_password(ADMIN_PASSWORD)
    if existing is None:
        await db.admins.insert_one({
            "email": ADMIN_EMAIL,
            "password_hash": hashed,
            "role": ROLE_SUPER_ADMIN,
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        logger.info(f"Admin seeded: {ADMIN_EMAIL}")
    else:
        updates = {}
        if not verify_password(ADMIN_PASSWORD, existing.get("password_hash", "")):
            updates["password_hash"] = hashed
        if existing.get("role") in {None, "admin"}:
            updates["role"] = ROLE_SUPER_ADMIN
        if updates:
            await db.admins.update_one({"email": ADMIN_EMAIL}, {"$set": updates})
            logger.info(f"Admin updated ({', '.join(updates.keys())}): {ADMIN_EMAIL}")


# ---------- Email helpers ----------
def _build_contact_html(payload: ContactCreate) -> str:
    return f"""
    <div style="font-family: Arial, sans-serif; max-width:600px; margin:0 auto; color:#0A192F;">
      <div style="background:#02C0FF; color:#fff; padding:24px; border-radius:12px 12px 0 0;">
        <h2 style="margin:0;">Nieuw bericht via PearBlue website</h2>
      </div>
      <table style="width:100%; border-collapse:collapse; background:#fff; padding:24px;">
        <tr><td><strong>Naam:</strong></td><td>{payload.name}</td></tr>
        <tr><td><strong>E-mail:</strong></td><td>{payload.email}</td></tr>
        <tr><td><strong>Telefoon:</strong></td><td>{payload.phone or '-'}</td></tr>
        <tr><td><strong>Bedrijf:</strong></td><td>{payload.company or '-'}</td></tr>
        <tr><td><strong>Onderwerp:</strong></td><td>{payload.subject or '-'}</td></tr>
        <tr><td style="vertical-align:top;"><strong>Bericht:</strong></td><td style="white-space:pre-wrap;">{payload.message}</td></tr>
      </table>
    </div>
    """


async def _send_contact_email(payload: ContactCreate) -> bool:
    if not RESEND_API_KEY:
        logger.info("RESEND_API_KEY not configured — skipping email send.")
        return False
    params = {
        "from": SENDER_EMAIL,
        "to": [CONTACT_RECIPIENT_EMAIL],
        "reply_to": payload.email,
        "subject": f"[PearBlue] {payload.subject or 'Nieuw contactbericht'} — {payload.name}",
        "html": _build_contact_html(payload),
    }
    try:
        result = await asyncio.to_thread(resend.Emails.send, params)
        logger.info(f"Email sent: {result}")
        return True
    except Exception as e:
        logger.error(f"Failed to send email: {e}")
        return False


# ---------- Chat helpers ----------
CHATBOT_SYSTEM_PROMPT = (
    "Je bent 'Pear', de vriendelijke digitale assistent van PearBlue — een Nederlands "
    "bureau voor ICT & Media Design. Beantwoord vragen over PearBlue's diensten en prijzen "
    "kort en helder (max 4 zinnen). Wees warm, professioneel en behulpzaam. Detecteer de "
    "taal van de gebruiker (NL of EN) en antwoord in dezelfde taal.\n\n"
    "Kerninformatie over PearBlue:\n"
    "- 'Jouw Complete Digitale Partner' — innovatief, duurzaam, betaalbaar\n"
    "- Vestiging: Nederland, Delfzijl\n"
    "- KVK: 87201607 · Vestigingsnummer 000053124294\n"
    "- Contact: info@pearblue.nl · +31 596 229 030\n\n"
    "Drie pakketten:\n"
    "1) Website — vanaf €200. Ontwerp, copywriting, hosting, meertalig (NL/EN), basis SEO.\n"
    "2) ICT Diensten — vanaf €100. Netwerkontwerp, cloud, beheer & 24/7 monitoring, security, "
    "device-management, audits & roadmap.\n"
    "3) Cybersecurity — vanaf €5 per actieve machine. Bitdefender GravityZone Elite met EDR, "
    "firewall, encryptie en risk management. Beheerd of onbeheerd. Geen langlopende contracten.\n\n"
    "Voor concrete offertes of afspraken: verwijs beleefd naar de contact-pagina "
    "(/contact) of info@pearblue.nl. Als een klant naar het klantportaal vraagt "
    "(facturen, projecten, tickets), verwijs naar /portal — daar kunnen ze inloggen "
    "met Zoho of toegang aanvragen. Verzin nooit prijzen of feiten die niet in deze "
    "context staan — zeg dan dat je het navraagt of verwijs naar contact."
)


# ---------- Routes ----------
@api_router.get("/")
async def root():
    return {
        "message": "PearBlue API is running",
        "resend_configured": bool(RESEND_API_KEY),
        "llm_configured": bool(EMERGENT_LLM_KEY),
    }


@api_router.get("/health")
async def health():
    return {"status": "ok"}


# ---- Auth ----
@api_router.post("/auth/login", response_model=LoginResponse)
async def login(payload: LoginRequest):
    email = payload.email.lower().strip()
    admin = await db.admins.find_one({"email": email}, {"_id": 0})
    if admin is None or not verify_password(payload.password, admin.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_access_token(email=email, role=admin.get("role", "admin"))
    return LoginResponse(access_token=token, user={"email": email, "role": admin.get("role", "admin")})


@api_router.get("/auth/me")
async def auth_me(current=Depends(require_admin)):
    return current


# ---- Contact ----
@api_router.post("/contact", response_model=ContactMessage)
async def create_contact(payload: ContactCreate, request: Request):
    # IP-level defenses
    if await _is_ip_manually_blocked(request):
        await _record_block(request, "manual_block", "/api/contact")
        raise HTTPException(status_code=403, detail="Forbidden")
    try:
        _public_rate_limit(request, "/api/contact", window_seconds=300, max_hits=5)
    except HTTPException:
        await _record_block(request, "rate_limit", "/api/contact")
        raise
    # Spam gate on message
    is_spam, reason = _detect_spam(f"{payload.subject or ''} {payload.message}")
    if is_spam:
        # Instead of hard-rejecting, still persist as a spam-marked record so the
        # admin can review/delete via the Spam sub-tab.
        await _record_block(request, "spam", "/api/contact", {"spam_reason": reason})
        doc = {
            "id": str(uuid.uuid4()),
            "ticket_ref": _new_ticket_ref(),
            "name": payload.name, "email": payload.email, "phone": payload.phone,
            "company": payload.company, "subject": payload.subject, "message": payload.message,
            "language": payload.language, "email_sent": False,
            "spam": True, "spam_reason": reason,
            "status": "new", "priority": "P4", "assigned_to": None, "notes": [],
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.contact_messages.insert_one(doc)
        raise HTTPException(status_code=400, detail={"message": "Bericht is als spam gedetecteerd.", "reason": reason})
    email_sent = await _send_contact_email(payload)
    msg = ContactMessage(**payload.model_dump(), email_sent=email_sent, ticket_ref=_new_ticket_ref())
    doc = msg.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    doc['status'] = 'new'  # new | in_progress | on_hold | done | archived
    doc['priority'] = 'P3'  # P1 (highest) | P2 | P3 | P4 | Major
    doc['assigned_to'] = None
    doc['notes'] = []
    doc['spam'] = False
    await db.contact_messages.insert_one(doc)
    return msg


@api_router.get("/contact", response_model=List[ContactMessage])
async def list_contacts(mailbox_id: Optional[str] = None, current=Depends(require_admin)):
    """List contact messages, filtered by:
      1. The caller's role — messages linked to an IMAP mailbox are only
         visible if the caller's role is in that mailbox's `allowed_roles`
         (super_admin bypasses this check). Web-form messages (no mailbox
         link) are always visible to anyone with `messages` permission.
      2. Optional `?mailbox_id=X` for tab-switching in the CMS Berichten UI.
    """
    query: dict = {}
    role = current.get("role")
    if role != "super_admin":
        # Which mailbox IDs is this role allowed to read?
        mailboxes_cursor = db.mailboxes.find({}, {"id": 1, "allowed_roles": 1})
        allowed_ids: list[str] = []
        async for mb in mailboxes_cursor:
            roles = mb.get("allowed_roles") or []
            # Empty allowed_roles = "everyone with messages permission" (default)
            if not roles or role in roles:
                allowed_ids.append(mb["id"])
        # Show either: web-form messages (no mailbox link) OR mailbox
        # messages from an allowed mailbox.
        query = {"$or": [
            {"imap_source": {"$exists": False}, "source_mailbox_id": {"$exists": False}},
            {"imap_source.mailbox_id": {"$in": allowed_ids}},
            {"source_mailbox_id": {"$in": allowed_ids}},
        ]}
    if mailbox_id:
        # AND the mailbox filter on top of the RBAC filter.
        mbox_filter = {"$or": [
            {"imap_source.mailbox_id": mailbox_id},
            {"source_mailbox_id": mailbox_id},
        ]}
        query = {"$and": [query, mbox_filter]} if query else mbox_filter
    items = await db.contact_messages.find(query, {"_id": 0}).sort("created_at", -1).to_list(500)
    for i in items:
        if isinstance(i.get('created_at'), str):
            i['created_at'] = datetime.fromisoformat(i['created_at'])
        # Strip heavy attachment payloads from list view
        if i.get("attachments"):
            i["attachments"] = [
                {k: v for k, v in a.items() if k != "data_b64"} for a in i["attachments"]
            ]
    return items


@api_router.get("/admin/mailboxes/accessible")
async def list_accessible_mailboxes(current=Depends(require_admin)):
    """Return the mailboxes the calling user is allowed to see, with
    per-mailbox message counts. Powers the mailbox-switcher pills at the
    top of the CMS Berichten tab."""
    role = current.get("role")
    mailboxes = await db.mailboxes.find({}, {"_id": 0, "password": 0}).to_list(50)
    accessible = []
    for mb in mailboxes:
        roles = mb.get("allowed_roles") or []
        if role != "super_admin" and roles and role not in roles:
            continue
        count = await db.contact_messages.count_documents({"$or": [
            {"imap_source.mailbox_id": mb["id"]},
            {"source_mailbox_id": mb["id"]},
        ]})
        mb["message_count"] = count
        accessible.append(mb)
    # Also expose the "web forms / no mailbox" pseudo-tab so the UI can
    # offer a switcher between "All my mailboxes" and "Web forms only".
    web_count = await db.contact_messages.count_documents({
        "imap_source": {"$exists": False},
        "source_mailbox_id": {"$exists": False},
    })
    return {"mailboxes": accessible, "web_form_count": web_count}


@api_router.post("/quote", response_model=QuoteRequest)
async def create_quote(payload: QuoteCreate):
    q = QuoteRequest(**payload.model_dump())
    doc = q.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.quote_requests.insert_one(doc)
    if RESEND_API_KEY:
        # Build wishlist section for the email
        wishlist_lines: List[str] = []
        if payload.wishlist_items:
            wishlist_lines.append("\n\n--- Wishlist / Calculator ---")
            for it in payload.wishlist_items:
                qty = it.get("qty") or 1
                label = it.get("label") or it.get("id") or "item"
                unit = it.get("unit") or ""
                price = it.get("price")
                price_s = f" — €{price}" if price is not None else ""
                wishlist_lines.append(f"• {label} × {qty} {unit}{price_s}")
        if payload.wishlist_totals:
            t = payload.wishlist_totals
            wishlist_lines.append(
                f"\nTotalen (excl. btw): eenmalig €{t.get('oneOff', 0)}, per maand €{t.get('monthly', 0)}, per uur €{t.get('hourly', 0)}"
            )
            if t.get("grandTotal") is not None:
                wishlist_lines.append(f"Eindtotaal (incl. 21% btw): €{t.get('grandTotal')}")

        story_block = f"\n\n--- Sfeer & verhaal van de website ---\n{payload.story}" if payload.story else ""
        custom_block = f"\n\n--- Anders / maatwerk-verzoek ---\n{payload.custom_request}" if payload.custom_request else ""

        contact_like = ContactCreate(
            name=payload.name,
            email=payload.email,
            company=payload.company,
            subject=f"Offerte-aanvraag — {payload.company or payload.name}",
            message=(
                f"Pagina's: {payload.pages}\nBudget: {payload.budget}\nDiensten: {', '.join(payload.services)}\n\n"
                f"{payload.description or ''}"
                f"{story_block}"
                f"{custom_block}"
                + ("\n" + "\n".join(wishlist_lines) if wishlist_lines else "")
            ),
            language=payload.language,
        )
        await _send_contact_email(contact_like)
    return q


# ---- Projects (public GET; protected POST/DELETE) ----
@api_router.get("/projects", response_model=List[Project])
async def list_projects(include_archived: bool = False):
    q = {} if include_archived else {"archived": {"$ne": True}}
    items = await db.projects.find(q, {"_id": 0}).sort("created_at", -1).to_list(500)
    for i in items:
        if isinstance(i.get('created_at'), str):
            i['created_at'] = datetime.fromisoformat(i['created_at'])
    return items


@api_router.get("/admin/projects/all")
async def admin_list_projects(current=Depends(require_admin)):
    """Admin-only: returns all projects including archived, without response-model coercion."""
    items = await db.projects.find({}, {"_id": 0}).sort("created_at", -1).to_list(500)
    return items


@api_router.post("/projects", response_model=Project)
async def create_project(payload: ProjectCreate, current=Depends(require_admin)):
    p = Project(**payload.model_dump())
    doc = p.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.projects.insert_one(doc)
    return p


@api_router.delete("/projects/{project_id}")
async def delete_project(project_id: str, current=Depends(require_admin)):
    result = await db.projects.delete_one({"id": project_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"status": "deleted", "id": project_id}


# ---- Chat stats (admin) ----
@api_router.get("/chat/stats")
async def chat_stats(days: int = 30, from_: Optional[str] = Query(None, alias="from"), to: Optional[str] = None, current=Depends(require_admin)):
    from datetime import date
    # Support custom range via ?from=YYYY-MM-DD&to=YYYY-MM-DD
    days = max(1, min(days, 1825))  # up to 5 years
    now = datetime.now(timezone.utc)
    if from_ and to:
        try:
            start = datetime.fromisoformat(from_).replace(tzinfo=timezone.utc)
            end = datetime.fromisoformat(to).replace(hour=23, minute=59, second=59, tzinfo=timezone.utc)
            days = max(1, (end.date() - start.date()).days + 1)
            since = start
        except Exception:
            since = now - timedelta(days=days - 1)
    else:
        since = now - timedelta(days=days - 1)
    cutoff = since.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
    cursor = db.chat_messages.find(
        {"created_at": {"$gte": cutoff}},
        {"_id": 0, "created_at": 1, "session_id": 1, "language": 1},
    )
    per_day: dict[str, int] = {}
    sessions: set[str] = set()
    per_lang: dict[str, int] = defaultdict(int)
    total = 0
    async for doc in cursor:
        total += 1
        s = doc.get("session_id")
        if s:
            sessions.add(s)
        per_lang[doc.get("language") or "unknown"] += 1
        ca = doc.get("created_at")
        try:
            d = datetime.fromisoformat(ca).date().isoformat() if isinstance(ca, str) else ca.date().isoformat()
        except Exception:
            continue
        per_day[d] = per_day.get(d, 0) + 1
    # Build a dense series for the last N days
    series = []
    for i in range(days):
        day = (since + timedelta(days=i)).date().isoformat()
        series.append({"date": day, "count": per_day.get(day, 0)})
    total_messages_ever = await db.chat_messages.count_documents({})
    # Cost estimate — Claude Sonnet 4.6 approximate token usage per turn + Emergent LLM pricing
    # Assumption: avg ~500 input + ~350 output tokens per user message.
    # Emergent LLM Key charges roughly $3 / 1M input + $15 / 1M output (Anthropic passthrough).
    input_toks = total * 500
    output_toks = total * 350
    est_usd = (input_toks / 1_000_000) * 3.0 + (output_toks / 1_000_000) * 15.0
    est_eur = est_usd * 0.92  # rough USD→EUR
    # Emergent LLM Key credit: 1 credit = $0.01 (matches Emergent portal display)
    est_credits = round(est_usd * 100, 1)
    return {
        "days": days,
        "total_in_range": total,
        "total_messages_ever": total_messages_ever,
        "unique_sessions_in_range": len(sessions),
        "per_day": series,
        "per_language": dict(per_lang),
        "rate_limit_per_hour": CHAT_RATE_LIMIT_PER_HOUR,
        "cost": {
            "estimated_credits": est_credits,
            "estimated_eur": round(est_eur, 2),
            "estimated_usd": round(est_usd, 2),
            "avg_input_tokens_per_msg": 500,
            "avg_output_tokens_per_msg": 350,
            "note": "Schatting op basis van gemiddelde tokenverbruik per bericht.",
        },
    }


# ---- Chatbot ----
# Simple regex-based spam signals (fast, no LLM cost)
_SPAM_PATTERNS = [
    _re.compile(r"https?://\S+", _re.I),                           # URL spam
    _re.compile(r"\b(bitcoin|forex|crypto pump|onlyfans|xxx)\b", _re.I),
    _re.compile(r"(.)\1{9,}"),                                     # 10+ repeated chars
    _re.compile(r"\b\d{10,}\b"),                                   # long digit runs (phone spam)
]

_MIN_INTERVAL_SECONDS = 2  # anti-flood: 2s between messages per IP
_last_chat_ts: dict = defaultdict(float)


def _detect_spam(text: str) -> tuple[bool, str]:
    if not text or len(text.strip()) < 2:
        return True, "empty"
    if len(text) > 2000:
        return True, "too_long"
    for pat in _SPAM_PATTERNS:
        if pat.search(text):
            return True, f"pattern:{pat.pattern[:30]}"
    # simple caps-shout detection (all uppercase + long)
    alpha = [c for c in text if c.isalpha()]
    if len(alpha) > 40 and sum(1 for c in alpha if c.isupper()) / len(alpha) > 0.85:
        return True, "shout"
    return False, ""


# ---- Public form rate-limiter + Cybersecurity block logger ----
_PUB_RATE: dict[str, list[float]] = defaultdict(list)


def _parse_ua(ua: str) -> dict:
    """Extract OS / browser / device from a user-agent string (best-effort)."""
    ua = (ua or "").lower()
    os_name = "Onbekend"
    if "windows nt 10" in ua: os_name = "Windows 10/11"
    elif "windows nt 6.3" in ua: os_name = "Windows 8.1"
    elif "windows" in ua: os_name = "Windows"
    elif "mac os x" in ua or "macintosh" in ua: os_name = "macOS"
    elif "android" in ua: os_name = "Android"
    elif "iphone" in ua or "ipad" in ua or "ios" in ua: os_name = "iOS"
    elif "linux" in ua: os_name = "Linux"
    browser = "Onbekend"
    if "edg/" in ua: browser = "Edge"
    elif "chrome/" in ua and "chromium" not in ua: browser = "Chrome"
    elif "firefox/" in ua: browser = "Firefox"
    elif "safari/" in ua and "chrome/" not in ua: browser = "Safari"
    elif "curl/" in ua: browser = "cURL"
    elif "python-" in ua or "httpx" in ua: browser = "Python client"
    elif "bot" in ua or "crawler" in ua or "spider" in ua: browser = "Bot/Crawler"
    device = "Desktop"
    if "mobile" in ua or "iphone" in ua or "android" in ua: device = "Mobile"
    elif "tablet" in ua or "ipad" in ua: device = "Tablet"
    return {"os": os_name, "browser": browser, "device": device}


async def _record_block(request: Request, reason: str, endpoint: str, extra: dict | None = None):
    """Persist a blocked request into db.cybersec_blocks (unblocked=False by default)."""
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "unknown").split(",")[0].strip()
    ua = request.headers.get("user-agent", "")[:300]
    parsed = _parse_ua(ua)
    # Country from Cloudflare / Kubernetes header if available; else "Unknown"
    country = request.headers.get("cf-ipcountry") or request.headers.get("x-country") or "Onbekend"
    doc = {
        "id": str(uuid.uuid4()),
        "ip": ip,
        "user_agent": ua,
        "referer": request.headers.get("referer", "")[:300],
        "endpoint": endpoint,
        "method": request.method,
        "reason": reason,  # "rate_limit" | "honeypot" | "spam" | "captcha" | "manual_block"
        "os": parsed["os"],
        "browser": parsed["browser"],
        "device": parsed["device"],
        "country": country,
        "extra": extra or {},
        "unblocked": False,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.cybersec_blocks.insert_one(doc)


def _public_rate_limit(request: Request, endpoint: str, window_seconds: int = 300, max_hits: int = 5):
    """Simple in-memory IP rate limiter for public POST endpoints. Raises 429 when exceeded."""
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "unknown").split(",")[0].strip()
    key = f"{endpoint}:{ip}"
    # Check unblock status — if IP is manually blocked forever, honor it.
    # We rely on the async check right before this; caller can await _is_ip_blocked separately.
    now = time.time()
    hits = [t for t in _PUB_RATE[key] if now - t < window_seconds]
    if len(hits) >= max_hits:
        raise HTTPException(status_code=429, detail={
            "message": "Te veel verzoeken vanaf dit IP-adres. Probeer het later opnieuw.",
            "message_en": "Too many requests from this IP. Please try again later.",
            "retry_after_seconds": window_seconds,
        })
    hits.append(now)
    _PUB_RATE[key] = hits


async def _is_ip_manually_blocked(request: Request) -> bool:
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "unknown").split(",")[0].strip()
    doc = await db.cybersec_manual_blocks.find_one({"ip": ip, "active": True}, {"_id": 0})
    return bool(doc)


def _chat_rate_check(request: Request) -> int:
    """Return remaining allowance for this IP; raise 429 if exhausted."""
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "unknown").split(",")[0].strip()
    now = datetime.now(timezone.utc)
    # Anti-flood: 2 seconds between messages
    prev_ts = _last_chat_ts.get(ip, 0.0)
    if prev_ts and (now.timestamp() - prev_ts) < _MIN_INTERVAL_SECONDS:
        raise HTTPException(status_code=429, detail={
            "message": "Rustig aan — wacht 2 seconden.",
            "message_en": "Slow down — wait 2 seconds.",
            "retry_after_seconds": _MIN_INTERVAL_SECONDS,
        })
    _last_chat_ts[ip] = now.timestamp()
    window_start = now - timedelta(hours=1)
    hits = [t for t in _chat_rate_store[ip] if t > window_start]
    if len(hits) >= CHAT_RATE_LIMIT_PER_HOUR:
        raise HTTPException(status_code=429, detail={
            "message": "Te veel berichten. Probeer het later opnieuw.",
            "message_en": "Too many messages. Please try again later.",
            "retry_after_minutes": 60,
        })
    hits.append(now)
    _chat_rate_store[ip] = hits
    return max(0, CHAT_RATE_LIMIT_PER_HOUR - len(hits))


@api_router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(payload: ChatRequest, request: Request):
    if not EMERGENT_LLM_KEY:
        raise HTTPException(status_code=503, detail="Chat service not configured")
    if await _is_ip_manually_blocked(request):
        await _record_block(request, "manual_block", "/api/chat")
        raise HTTPException(status_code=403, detail="Forbidden")
    # Spam gate — reject before hitting the LLM
    is_spam, reason = _detect_spam(payload.message)
    if is_spam:
        await db.chat_messages.insert_one({
            "session_id": payload.session_id,
            "user_message": payload.message[:200],
            "bot_reply": None,
            "spam": True,
            "spam_reason": reason,
            "language": payload.language,
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        await _record_block(request, "spam", "/api/chat", {"spam_reason": reason, "session_id": payload.session_id})
        raise HTTPException(status_code=400, detail={
            "message": "Je bericht is als spam gedetecteerd. Herformuleer zonder links of speciale tekens.",
            "message_en": "Your message was flagged as spam. Please rephrase without links or special characters.",
            "reason": reason,
        })
    try:
        remaining = _chat_rate_check(request)
    except HTTPException:
        await _record_block(request, "rate_limit", "/api/chat", {"session_id": payload.session_id})
        raise
    try:
        chat = LlmChat(
            api_key=EMERGENT_LLM_KEY,
            session_id=payload.session_id,
            system_message=CHATBOT_SYSTEM_PROMPT,
        ).with_model("anthropic", "claude-sonnet-4-6")
        response = await chat.send_message(UserMessage(text=payload.message))
        reply_text = response if isinstance(response, str) else str(response)
        await db.chat_messages.insert_one({
            "session_id": payload.session_id,
            "user_message": payload.message,
            "bot_reply": reply_text,
            "language": payload.language,
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        return ChatResponse(reply=reply_text, session_id=payload.session_id, remaining=remaining)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Chat error: {e}")
        raise HTTPException(status_code=500, detail="Chat failed")


# ---- Agent handoff (from chat "Vraag een agent" button) ----
class AgentHandoffPayload(BaseModel):
    session_id: str = Field(..., min_length=3)
    name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., min_length=3, max_length=200)
    subject: Optional[str] = None
    message: str = Field(..., min_length=5, max_length=2000)


@api_router.post("/chat/agent-handoff")
async def chat_agent_handoff(payload: AgentHandoffPayload, request: Request):
    """Client asked for a human. Log request, email support, schedule fallback if unanswered."""
    _chat_rate_check(request)  # same rate limit
    # Grab recent chat history from this session (last 20 exchanges) as context for the agent
    history = await db.chat_messages.find(
        {"session_id": payload.session_id, "spam": {"$ne": True}},
        {"_id": 0, "user_message": 1, "bot_reply": 1, "created_at": 1},
    ).sort("created_at", -1).to_list(20)
    history.reverse()
    history_html = "".join([
        f"<p><strong>{_html.escape(payload.name)}:</strong> {_html.escape(m.get('user_message') or '')}</p>"
        f"<p style='color:#64748b'><em>PearBlue AI:</em> {_html.escape((m.get('bot_reply') or '')[:600])}</p><hr/>"
        for m in history[-10:]
    ]) or "<p><em>Geen recente chat-historie.</em></p>"

    subject = payload.subject or f"Chat handoff — {payload.name}"
    body = f"""
    <h2>Nieuwe agent-handoff vanuit chatbot</h2>
    <p><strong>Naam:</strong> {_html.escape(payload.name)}<br/>
       <strong>E-mail:</strong> <a href="mailto:{_html.escape(payload.email)}">{_html.escape(payload.email)}</a><br/>
       <strong>Sessie:</strong> <code>{_html.escape(payload.session_id)}</code></p>
    <h3>Vraag</h3>
    <p style="white-space:pre-wrap">{_html.escape(payload.message)}</p>
    <h3>Laatste chat-uitwisseling</h3>
    {history_html}
    <p style="color:#94a3b8; font-size:12px">Antwoord binnen 2 minuten of er volgt automatisch een reminder.</p>
    """
    handoff_doc = {
        "id": str(uuid.uuid4()),
        "session_id": payload.session_id,
        "name": payload.name,
        "email": payload.email,
        "message": payload.message,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "acknowledged": False,
        "reminder_sent": False,
    }
    await db.chat_handoffs.insert_one(handoff_doc)
    await _send_email(CONTACT_RECIPIENT_EMAIL, f"[Chat] {subject}", body,
                      reply_to=payload.email)
    # Schedule fallback: 2 minutes later, send a "still waiting" reminder if not acknowledged
    async def fallback():
        await asyncio.sleep(120)
        doc = await db.chat_handoffs.find_one({"id": handoff_doc["id"]})
        if doc and not doc.get("acknowledged") and not doc.get("reminder_sent"):
            await db.chat_handoffs.update_one({"id": handoff_doc["id"]}, {"$set": {"reminder_sent": True}})
            await _send_email(
                CONTACT_RECIPIENT_EMAIL,
                f"[URGENT · Chat] Geen antwoord op {payload.name}",
                f"<p>Al 2 minuten geen antwoord op de chat-vraag van <strong>{_html.escape(payload.name)}</strong> "
                f"(<a href='mailto:{_html.escape(payload.email)}'>{_html.escape(payload.email)}</a>).</p>"
                f"<p>Bericht: {_html.escape(payload.message)}</p>"
                f"<p style='color:#94a3b8; font-size:12px'>Handoff-ID: {handoff_doc['id']}</p>",
                reply_to=payload.email,
            )
    asyncio.create_task(fallback())
    return {"status": "queued", "handoff_id": handoff_doc["id"]}


@api_router.post("/chat/agent-handoff/{handoff_id}/ack")
async def ack_handoff(handoff_id: str, current=Depends(require_admin)):
    res = await db.chat_handoffs.update_one({"id": handoff_id}, {"$set": {"acknowledged": True, "acknowledged_by": current.get("email")}})
    if res.modified_count == 0:
        raise HTTPException(404, "Handoff not found")
    return {"status": "acknowledged"}


# ---- Site settings ----
@api_router.get("/settings", response_model=SiteSettings)
async def get_settings():
    doc = await db.site_settings.find_one({"_id": "singleton"}, {"_id": 0})
    return SiteSettings(**(doc or {}))


@api_router.put("/settings", response_model=SiteSettings)
async def update_settings(payload: SiteSettingsUpdate, current=Depends(require_admin)):
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    await db.site_settings.update_one(
        {"_id": "singleton"},
        {"$set": updates},
        upsert=True,
    )
    doc = await db.site_settings.find_one({"_id": "singleton"}, {"_id": 0})
    return SiteSettings(**(doc or {}))


# ---------------------------------------------------------------------------
# Deployment vault — admin-facing scratchpad for the env vars needed on the
# hosting platform (Render/Vercel/etc.). Values are encrypted at rest via the
# same Fernet cipher used for Zoho tokens.
#
# IMPORTANT: This vault does NOT drive runtime behaviour. Changing a value
# here does not restart the process or reconfigure anything — the admin
# copies the value to their deployment platform manually. The vault exists
# so the admin has ONE place with all keys + inline documentation, which is
# vastly less error-prone than juggling notes and dashboards.
# ---------------------------------------------------------------------------
DEPLOYMENT_VAULT_KEYS = [
    "MONGO_URL", "DB_NAME", "EMERGENT_LLM_KEY",
    "ZOHO_CLIENT_ID", "ZOHO_CLIENT_SECRET",
    "ZOHO_BOOKS_ORG_ID", "ZOHO_PROJECTS_PORTAL_ID", "ZOHO_DESK_ORG_ID",
    "STRIPE_SECRET_KEY", "STRIPE_WEBHOOK_SECRET",
    "TOKEN_ENCRYPTION_KEY",
    "RESEND_API_KEY",
    "JWT_SECRET", "SESSION_SECRET",
    "FRONTEND_URL", "CORS_ORIGINS",
    "SUPER_ADMIN_EMAILS",
]


@api_router.get("/admin/deployment/vault")
async def get_deployment_vault(current=Depends(require_admin)):
    """Return the admin's saved vault + which vars are currently set in the
    running process's environment (for a "✓ SET" indicator in the CMS)."""
    doc = await db.deployment_vault.find_one({"_id": "singleton"}, {"_id": 0}) or {}
    vault = {}
    for k in DEPLOYMENT_VAULT_KEYS:
        stored = doc.get(k, "")
        vault[k] = dec_secret(stored) if stored else ""
    env_status = {k: bool(os.environ.get(k)) for k in DEPLOYMENT_VAULT_KEYS}
    return {
        "vault": vault,
        "env_status": env_status,
        "updated_at": doc.get("updated_at"),
        "updated_by": doc.get("updated_by"),
    }


@api_router.put("/admin/deployment/vault")
async def update_deployment_vault(payload: Dict[str, Any], current=Depends(require_admin)):
    updates: Dict[str, Any] = {}
    for k, v in (payload or {}).items():
        if k not in DEPLOYMENT_VAULT_KEYS:
            continue
        if not isinstance(v, str):
            continue
        v = v.strip()
        if len(v) > 4000:
            raise HTTPException(status_code=400, detail=f"{k} too long")
        updates[k] = enc_secret(v) if v else ""
    if not updates:
        return {"ok": True, "updated": 0}
    updates["updated_at"] = datetime.now(timezone.utc).isoformat()
    updates["updated_by"] = current.get("email")
    await db.deployment_vault.update_one(
        {"_id": "singleton"},
        {"$set": updates},
        upsert=True,
    )
    return {"ok": True, "updated": len([k for k in updates if k in DEPLOYMENT_VAULT_KEYS])}
@api_router.get("/site/maintenance")
async def get_public_maintenance(peek: Optional[str] = Query(None, max_length=128)):
    doc = await db.site_settings.find_one({"_id": "singleton"}, {"_id": 0}) or {}
    # Migrate legacy `maintenance_mode` bool into the new tri-state site_status.
    site_status = doc.get("site_status")
    if not site_status:
        site_status = "maintenance" if doc.get("maintenance_mode") else "live"
    if site_status not in ("live", "maintenance", "coming_soon"):
        site_status = "live"
    # A valid, unexpired, non-revoked sneak-peek token lets a selected visitor
    # through the public gate even while the site is "coming_soon"/"maintenance".
    peek_valid = False
    if peek:
        tok = await db.sneak_peek_tokens.find_one({"_id": peek})
        if tok:
            revoked = bool(tok.get("revoked", False))
            not_expired = (tok.get("expires_at") or "") >= datetime.now(timezone.utc).isoformat()
            peek_valid = (not revoked) and not_expired
    return {
        "site_status": site_status,
        "site_status_lang": doc.get("site_status_lang") or "auto",
        "maintenance_bg_mode": doc.get("maintenance_bg_mode") or "dynamic",
        "maintenance_bg_url": doc.get("maintenance_bg_url") or "",
        "version": APP_VERSION,
        "peek_valid": peek_valid,
    }


# ---------------------------------------------------------------------------
# Sneak-peek links — time-limited bypass of the public maintenance/coming-soon
# gate. The admin generates a link valid for a chosen number of hours (1–48);
# anyone opening it is treated as a "peek visitor" and can view the real site
# even while it's officially "Binnenkort" or in onderhoud. Revocable & expiring.
# ---------------------------------------------------------------------------
SNEAK_PEEK_HOURS = sorted({1, 2, 4, 8, 16, 24, 48})


@api_router.post("/admin/sneak-peek")
async def create_sneak_peek(payload: SneakPeekCreate, current=Depends(require_admin)):
    if payload.validity_hours not in SNEAK_PEEK_HOURS:
        raise HTTPException(status_code=400, detail="validity_hours must be one of 1,2,4,8,16,24,48")
    token = secrets.token_urlsafe(32)
    created = datetime.now(timezone.utc)
    expires = created + timedelta(hours=payload.validity_hours)
    doc = {
        "_id": token,
        "created_at": created.isoformat(),
        "expires_at": expires.isoformat(),
        "validity_hours": payload.validity_hours,
        "note": (payload.note or "").strip(),
        "created_by": current.get("email"),
        "revoked": False,
    }
    await db.sneak_peek_tokens.insert_one(doc)
    front = (os.environ.get("FRONTEND_URL") or "").strip().rstrip("/")
    return {
        "token": token,
        "url": f"{front}/?peek={token}" if front else None,
        "created_at": doc["created_at"],
        "expires_at": doc["expires_at"],
        "validity_hours": payload.validity_hours,
        "note": doc["note"],
    }


@api_router.get("/admin/sneak-peek")
async def list_sneak_peeks(current=Depends(require_admin)):
    now = datetime.now(timezone.utc).isoformat()
    out = []
    async for d in db.sneak_peek_tokens.find().sort("created_at", -1):
        out.append({
            "token": d["_id"],
            "created_at": d.get("created_at"),
            "expires_at": d.get("expires_at"),
            "validity_hours": d.get("validity_hours"),
            "note": d.get("note", ""),
            "created_by": d.get("created_by"),
            "revoked": bool(d.get("revoked", False)),
            "expired": bool(d.get("revoked")) or (d.get("expires_at") or "") < now,
        })
    return out


@api_router.delete("/admin/sneak-peek/{token}")
async def revoke_sneak_peek(token: str, current=Depends(require_admin)):
    res = await db.sneak_peek_tokens.update_one({"_id": token}, {"$set": {"revoked": True}})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Token not found")
    return {"ok": True}


# Public app version — read from backend .env APP_VERSION or fallback constant.
@api_router.get("/site/version")
async def get_public_version():
    return {"version": APP_VERSION}



# ---- Portal registrations ----
def _reg_admin_html(r: PortalRegistration) -> str:
    return f"""
    <div style="font-family: Arial, sans-serif; max-width:600px; margin:0 auto; color:#0A192F;">
      <div style="background:#02C0FF; color:#fff; padding:24px; border-radius:12px 12px 0 0;">
        <h2 style="margin:0;">Nieuwe klantportaal-aanvraag</h2>
      </div>
      <table style="width:100%; background:#fff; padding:24px;">
        <tr><td><strong>Naam:</strong></td><td>{r.name}</td></tr>
        <tr><td><strong>E-mail:</strong></td><td>{r.email}</td></tr>
        <tr><td><strong>Bedrijf:</strong></td><td>{r.company or '-'}</td></tr>
        <tr><td><strong>Telefoon:</strong></td><td>{r.phone or '-'}</td></tr>
        <tr><td style="vertical-align:top;"><strong>Bericht:</strong></td><td style="white-space:pre-wrap;">{r.message or '-'}</td></tr>
      </table>
      <p style="text-align:center; color:#0A192F;">Log in op het CMS om deze aanvraag goed te keuren of af te wijzen.</p>
    </div>
    """


def _reg_approved_html(r: PortalRegistration) -> str:
    return f"""
    <div style="font-family: Arial, sans-serif; max-width:600px; margin:0 auto; color:#0A192F;">
      <div style="background:#02C0FF; color:#fff; padding:24px; border-radius:12px 12px 0 0;">
        <h2 style="margin:0;">Welkom bij het PearBlue klantportaal, {r.name}!</h2>
      </div>
      <div style="background:#fff; padding:24px;">
        <p>Je aanvraag is goedgekeurd. Je hebt vanaf nu toegang tot ons klantportaal.</p>
        <p><strong>Zo log je in:</strong></p>
        <ol>
          <li>Ga naar <a href="https://sheet-converter-68.preview.emergentagent.com/portal">het klantportaal</a>.</li>
          <li>Klik op <strong>Inloggen met Zoho</strong>.</li>
          <li>Gebruik je Zoho-account ({r.email}) om in te loggen.</li>
        </ol>
        <p>Nog geen Zoho account? We nodigen je binnenkort uit via Zoho.</p>
        {f'<p style="background:#F0FBFF; padding:12px; border-radius:8px;"><em>Opmerking van onze kant:</em><br/>{r.admin_note}</p>' if r.admin_note else ''}
        <p>Vragen? Mail ons op <a href="mailto:info@pearblue.nl">info@pearblue.nl</a>.</p>
      </div>
    </div>
    """


def _reg_rejected_html(r: PortalRegistration) -> str:
    return f"""
    <div style="font-family: Arial, sans-serif; max-width:600px; margin:0 auto; color:#0A192F;">
      <div style="background:#0A192F; color:#fff; padding:24px; border-radius:12px 12px 0 0;">
        <h2 style="margin:0;">Update over je portaal-aanvraag</h2>
      </div>
      <div style="background:#fff; padding:24px;">
        <p>Hi {r.name}, bedankt voor je interesse in het PearBlue klantportaal.</p>
        <p>Op dit moment kunnen we je aanvraag helaas niet goedkeuren.</p>
        {f'<p style="background:#FEF2F2; padding:12px; border-radius:8px;"><em>Toelichting:</em><br/>{r.admin_note}</p>' if r.admin_note else ''}
        <p>Neem contact op via <a href="mailto:info@pearblue.nl">info@pearblue.nl</a> als je vragen hebt.</p>
      </div>
    </div>
    """


async def _send_email(to_email: str, subject: str, html: str, reply_to: Optional[str] = None) -> bool:
    if not RESEND_API_KEY:
        logger.info("RESEND not configured — skipping email.")
        return False
    params = {"from": SENDER_EMAIL, "to": [to_email], "subject": subject, "html": html}
    if reply_to:
        params["reply_to"] = reply_to
    try:
        result = await asyncio.to_thread(resend.Emails.send, params)
        logger.info(f"Email sent: {result}")
        return True
    except Exception as e:
        logger.error(f"Email send failed: {e}")
        return False


@api_router.post("/portal/register", response_model=PortalRegistration)
async def register_portal(payload: PortalRegistrationCreate, request: Request):
    # IP defenses + block logging
    if await _is_ip_manually_blocked(request):
        await _record_block(request, "manual_block", "/api/portal/register")
        raise HTTPException(status_code=403, detail="Forbidden")
    try:
        _public_rate_limit(request, "/api/portal/register", window_seconds=3600, max_hits=5)
    except HTTPException:
        await _record_block(request, "rate_limit", "/api/portal/register")
        raise
    # Spam gate on the free-text message
    combined = f"{payload.company or ''} {payload.message or ''}"
    is_spam, reason = _detect_spam(combined) if combined.strip() else (False, "")
    if is_spam:
        await _record_block(request, "spam", "/api/portal/register", {"spam_reason": reason})
        raise HTTPException(status_code=400, detail={"message": "Aanvraag geblokkeerd — spam-signalen gedetecteerd.", "reason": reason})

    reg = PortalRegistration(**payload.model_dump())
    doc = reg.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    if doc.get('reviewed_at'):
        doc['reviewed_at'] = doc['reviewed_at'].isoformat()
    await db.portal_registrations.insert_one(doc)
    # Notify admin
    await _send_email(
        CONTACT_RECIPIENT_EMAIL,
        f"[PearBlue] Nieuwe portaal-aanvraag — {reg.name}",
        _reg_admin_html(reg),
        reply_to=reg.email,
    )
    return reg


@api_router.get("/portal/registrations", response_model=List[PortalRegistration])
async def list_registrations(status_filter: Optional[str] = None, current=Depends(require_admin)):
    q: dict = {}
    if status_filter:
        q["status"] = status_filter
    items = await db.portal_registrations.find(q, {"_id": 0}).sort("created_at", -1).to_list(500)
    for i in items:
        if isinstance(i.get('created_at'), str):
            i['created_at'] = datetime.fromisoformat(i['created_at'])
        if isinstance(i.get('reviewed_at'), str):
            i['reviewed_at'] = datetime.fromisoformat(i['reviewed_at'])
    return items


@api_router.patch("/portal/registrations/{reg_id}", response_model=PortalRegistration)
async def review_registration(reg_id: str, payload: RegistrationReview, current=Depends(require_admin)):
    now = datetime.now(timezone.utc).isoformat()
    updates = {"status": payload.status, "reviewed_at": now}
    if payload.admin_note is not None:
        updates["admin_note"] = payload.admin_note
    if payload.assigned_to is not None:
        updates["assigned_to"] = payload.assigned_to or None
    result = await db.portal_registrations.update_one({"id": reg_id}, {"$set": updates})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Registration not found")
    doc = await db.portal_registrations.find_one({"id": reg_id}, {"_id": 0})
    if isinstance(doc.get('created_at'), str):
        doc['created_at'] = datetime.fromisoformat(doc['created_at'])
    if isinstance(doc.get('reviewed_at'), str):
        doc['reviewed_at'] = datetime.fromisoformat(doc['reviewed_at'])
    reg = PortalRegistration(**doc)
    # Notify customer
    if payload.status == "approved":
        await _send_email(reg.email, "Je PearBlue klantportaal is klaar", _reg_approved_html(reg))
    elif payload.status == "rejected":
        await _send_email(reg.email, "Update over je portaal-aanvraag", _reg_rejected_html(reg))
    return reg


# ---- Reviews (customer testimonials) ----
@api_router.post("/reviews", response_model=Review)
async def create_review(payload: ReviewCreate, request: Request):
    if await _is_ip_manually_blocked(request):
        await _record_block(request, "manual_block", "/api/reviews")
        raise HTTPException(status_code=403, detail="Forbidden")
    try:
        _public_rate_limit(request, "/api/reviews", window_seconds=3600, max_hits=3)
    except HTTPException:
        await _record_block(request, "rate_limit", "/api/reviews")
        raise
    is_spam, reason = _detect_spam(payload.quote)
    if is_spam:
        await _record_block(request, "spam", "/api/reviews", {"spam_reason": reason})
        raise HTTPException(status_code=400, detail={"message": "Review geblokkeerd — spam-signalen.", "reason": reason})
    r = Review(**payload.model_dump())
    doc = r.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.reviews.insert_one(doc)
    # Notify admin
    await _send_email(
        CONTACT_RECIPIENT_EMAIL,
        f"[PearBlue] Nieuwe klantbeoordeling — {r.rating}★ van {_html.escape(r.name)}",
        f"<p>{_html.escape(r.name)}{' · ' + _html.escape(r.company) if r.company else ''} heeft een {r.rating}-sterren review achtergelaten:</p><blockquote>{_html.escape(r.quote)}</blockquote><p>Open het CMS om deze te publiceren.</p>",
    )
    return r


@api_router.get("/reviews", response_model=List[Review])
async def list_reviews(featured: Optional[bool] = None):
    """Public list — always only approved reviews. Pass featured=true for homepage picks."""
    q: dict = {"approved": True}
    if featured is not None:
        q["featured"] = featured
    items = await db.reviews.find(q, {"_id": 0}).sort("created_at", -1).to_list(200)
    for i in items:
        if isinstance(i.get('created_at'), str):
            i['created_at'] = datetime.fromisoformat(i['created_at'])
    return items


@api_router.get("/reviews/all", response_model=List[Review])
async def list_all_reviews(current=Depends(require_admin)):
    items = await db.reviews.find({}, {"_id": 0}).sort("created_at", -1).to_list(500)
    for i in items:
        if isinstance(i.get('created_at'), str):
            i['created_at'] = datetime.fromisoformat(i['created_at'])
    return items


@api_router.patch("/reviews/{review_id}", response_model=Review)
async def update_review(review_id: str, payload: ReviewUpdate, current=Depends(require_admin)):
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    result = await db.reviews.update_one({"id": review_id}, {"$set": updates})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Review not found")
    doc = await db.reviews.find_one({"id": review_id}, {"_id": 0})
    if isinstance(doc.get('created_at'), str):
        doc['created_at'] = datetime.fromisoformat(doc['created_at'])
    return Review(**doc)


@api_router.delete("/reviews/{review_id}")
async def delete_review(review_id: str, current=Depends(require_admin)):
    result = await db.reviews.delete_one({"id": review_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Review not found")
    return {"status": "deleted"}


# ---- Review invitations (auto-poller + admin trigger) ----
@api_router.post("/admin/reviews/scan-invites")
async def admin_scan_review_invites(current=Depends(require_admin)):
    return await review_scan_now(db, _send_email)


class ManualReviewInvite(BaseModel):
    email: EmailStr
    project_name: Optional[str] = Field(None, max_length=200)
    invoice_id: Optional[str] = Field(None, max_length=100)


@api_router.post("/admin/reviews/send-invite")
async def admin_manual_review_invite(payload: ManualReviewInvite, current=Depends(require_admin)):
    """Manually send a single review invite — used from the CMS "Verstuur review-verzoek"
    button on paid invoices. Once Zoho Books is fully live the auto-scanner takes over."""
    from review_invites import send_manual_invite
    res = await send_manual_invite(
        db, _send_email,
        email=payload.email,
        name=payload.project_name or "PearBlue opdracht",
        subject_ref=payload.invoice_id,
    )
    await _log_activity(current.get("email"), "review_invite_manual", target=payload.email, meta={"delivered": res.get("delivered")})
    return res


@api_router.get("/admin/reviews/invite-log")
async def admin_invite_log(current=Depends(require_admin)):
    items = await db.review_invites.find({}, {"_id": 0}).sort("recorded_at", -1).to_list(200)
    return items


# ---- Public trust stats (for homepage) ----
@api_router.get("/stats/trust")
async def trust_stats():
    """Aggregate stats to show on the homepage. Cached implicitly by clients."""
    approved = await db.reviews.count_documents({"approved": True})
    # Average rating on approved reviews
    avg = 0.0
    if approved > 0:
        pipeline = [{"$match": {"approved": True}}, {"$group": {"_id": None, "avg": {"$avg": "$rating"}}}]
        cursor = db.reviews.aggregate(pipeline)
        async for row in cursor:
            avg = round(float(row.get("avg") or 0), 2)
            break
    # Completed projects = successful payment transactions (proxy) OR fall back to a manual count
    # Reasonable proxy: distinct paid Zoho invoices in payment_transactions
    completed_from_stripe = await db.payment_transactions.count_documents({"payment_status": "paid"})
    manual_bonus = int(os.environ.get("STATS_COMPLETED_PROJECTS_BASE", "0"))
    projects = completed_from_stripe + manual_bonus
    return {"reviews": approved, "avg": avg, "projects": projects}


# ============================================================================
# User management (Iteration 11) — CRUD over admins + Zoho link status
# ============================================================================
class UserCreatePayload(BaseModel):
    email: str = Field(..., min_length=3, max_length=200)
    role: str
    password: Optional[str] = None
    display_name: Optional[str] = None


class UserUpdatePayload(BaseModel):
    role: Optional[str] = None
    password: Optional[str] = None
    display_name: Optional[str] = None


@api_router.get("/admin/users")
async def list_users(current=Depends(require_permission("users"))):
    admins = await db.admins.find({}, {"_id": 0, "password_hash": 0}).to_list(500)
    zoho_users = await db.zoho_users.find({}, {"_id": 0, "email": 1}).to_list(500)
    zoho_emails = {(u.get("email") or "").lower().strip() for u in zoho_users if u.get("email")}
    out = []
    for a in admins:
        email_l = (a.get("email") or "").lower().strip()
        out.append({
            "email": a.get("email"),
            "role": a.get("role", "gebruiker"),
            "display_name": a.get("display_name"),
            "first_name": a.get("first_name") or "",
            "last_name": a.get("last_name") or "",
            "company": a.get("company") or "",
            "phone": a.get("phone") or "",
            "city": a.get("city") or "",
            "country": a.get("country") or "",
            "profile_picture": a.get("profile_picture") or "",
            "auth_source": a.get("auth_source", "password"),
            "zoho_linked": email_l in zoho_emails,
            "created_at": a.get("created_at"),
        })
    # Include zoho-only users not present in admins
    admin_emails = {(a.get("email") or "").lower().strip() for a in admins}
    for zu in zoho_users:
        email_l = (zu.get("email") or "").lower().strip()
        if email_l and email_l not in admin_emails:
            out.append({
                "email": zu.get("email"),
                "role": ROLE_GEBRUIKER,
                "display_name": None,
                "auth_source": "zoho",
                "zoho_linked": True,
                "created_at": None,
            })
    return sorted(out, key=lambda x: (x.get("email") or ""))


@api_router.post("/admin/users")
async def create_user(payload: UserCreatePayload, current=Depends(require_permission("users"))):
    if payload.role not in ALL_ROLES:
        raise HTTPException(400, f"Invalid role. Allowed: {ALL_ROLES}")
    # Only super_admin can create/edit other super_admins
    if payload.role == ROLE_SUPER_ADMIN and current.get("role") not in {ROLE_SUPER_ADMIN, "admin"}:
        raise HTTPException(403, "Only super_admin can assign super_admin role")
    email_l = payload.email.lower().strip()
    if await db.admins.find_one({"email": email_l}):
        raise HTTPException(409, "User already exists")
    doc = {
        "email": email_l,
        "role": payload.role,
        "display_name": payload.display_name,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "created_by": current.get("email"),
    }
    if payload.password:
        doc["password_hash"] = hash_password(payload.password)
    else:
        doc["password_hash"] = "zoho-oauth-only"
        doc["auth_source"] = "zoho"
    await db.admins.insert_one(doc)
    await _log_activity(current.get("email"), "user.create", email_l, {"role": payload.role})
    doc.pop("password_hash", None)
    doc.pop("_id", None)
    return doc


@api_router.patch("/admin/users/{email}")
async def update_user(email: str, payload: UserUpdatePayload, current=Depends(require_permission("users"))):
    email_l = email.lower().strip()
    existing = await db.admins.find_one({"email": email_l})
    if not existing:
        raise HTTPException(404, "User not found")
    if existing.get("role") == ROLE_SUPER_ADMIN and current.get("role") not in {ROLE_SUPER_ADMIN, "admin"}:
        raise HTTPException(403, "Only super_admin can modify super_admin accounts")
    updates = {}
    if payload.role is not None:
        if payload.role not in ALL_ROLES:
            raise HTTPException(400, f"Invalid role. Allowed: {ALL_ROLES}")
        if payload.role == ROLE_SUPER_ADMIN and current.get("role") not in {ROLE_SUPER_ADMIN, "admin"}:
            raise HTTPException(403, "Only super_admin can assign super_admin role")
        updates["role"] = payload.role
    if payload.display_name is not None:
        updates["display_name"] = payload.display_name
    if payload.password:
        updates["password_hash"] = hash_password(payload.password)
    if not updates:
        raise HTTPException(400, "Nothing to update")
    updates["updated_at"] = datetime.now(timezone.utc).isoformat()
    updates["updated_by"] = current.get("email")
    await db.admins.update_one({"email": email_l}, {"$set": updates})
    await _log_activity(current.get("email"), "user.update", email_l, {k: v for k, v in updates.items() if k != "password_hash"})
    return {"status": "updated"}


@api_router.delete("/admin/users/{email}")
async def delete_user(email: str, current=Depends(require_permission("users"))):
    email_l = email.lower().strip()
    if email_l == ADMIN_EMAIL.lower():
        raise HTTPException(400, "Cannot delete seed admin")
    existing = await db.admins.find_one({"email": email_l})
    if not existing:
        raise HTTPException(404, "User not found")
    if existing.get("role") == ROLE_SUPER_ADMIN and current.get("role") not in {ROLE_SUPER_ADMIN, "admin"}:
        raise HTTPException(403, "Only super_admin can delete super_admin accounts")
    await db.admins.delete_one({"email": email_l})
    await _log_activity(current.get("email"), "user.delete", email_l)
    return {"status": "deleted"}


@api_router.get("/admin/roles")
async def list_roles(current=Depends(require_permission("users"))):
    return [
        {"key": r, "permissions": sorted(list(ROLE_PERMS.get(r, set())))}
        for r in ALL_ROLES
    ]


@api_router.get("/admin/activity-log")
async def activity_log(limit: int = 100, current=Depends(require_permission("users"))):
    items = await db.activity_log.find({}, {"_id": 0}).sort("created_at", -1).to_list(min(limit, 500))
    return items


# ============================================================================
# Custom scripts (super_admin only) — inject in <head> and end of <body>
# ============================================================================
class CustomScripts(BaseModel):
    header_scripts: str = ""
    footer_scripts: str = ""


@api_router.get("/site/scripts")
async def public_get_scripts():
    """Public read — used by the frontend to inject custom scripts (Trustpilot, etc.)."""
    doc = await db.site_config.find_one({"_id": "scripts"}, {"_id": 0}) or {}
    return {"header_scripts": doc.get("header_scripts", ""), "footer_scripts": doc.get("footer_scripts", "")}


@api_router.put("/admin/scripts")
async def update_scripts(payload: CustomScripts, current=Depends(require_permission("scripts"))):
    await db.site_config.update_one(
        {"_id": "scripts"},
        {"$set": {"header_scripts": payload.header_scripts, "footer_scripts": payload.footer_scripts,
                  "updated_at": datetime.now(timezone.utc).isoformat(), "updated_by": current.get("email")}},
        upsert=True,
    )
    # Also persist to public/index.html for SSR crawlers (Trustpilot verification, GTB, Facebook debugger)
    try:
        idx_path = _Path("/app/frontend/public/index.html")
        if idx_path.exists():
            html_text = idx_path.read_text(encoding="utf-8")
            html_text = _re.sub(
                r"<!-- PB_HEADER_START -->.*?<!-- PB_HEADER_END -->",
                f"<!-- PB_HEADER_START -->{payload.header_scripts}<!-- PB_HEADER_END -->",
                html_text, flags=_re.DOTALL,
            )
            html_text = _re.sub(
                r"<!-- PB_FOOTER_START -->.*?<!-- PB_FOOTER_END -->",
                f"<!-- PB_FOOTER_START -->{payload.footer_scripts}<!-- PB_FOOTER_END -->",
                html_text, flags=_re.DOTALL,
            )
            idx_path.write_text(html_text, encoding="utf-8")
    except Exception as e:
        logger.warning(f"Failed to write scripts into index.html: {e}")
    await _log_activity(current.get("email"), "scripts.update", None,
                        {"header_len": len(payload.header_scripts), "footer_len": len(payload.footer_scripts)})
    return {"status": "saved"}


# ---- Feedback (public submissions + admin list) ----
class FeedbackPayload(BaseModel):
    page: str = Field(..., min_length=1, max_length=80)
    message: str = Field(..., min_length=5, max_length=2000)
    email: Optional[str] = Field(None, max_length=200)
    rating: Optional[int] = Field(None, ge=1, le=5)


def _client_ip(request: Request) -> str:
    xff = request.headers.get("x-forwarded-for", "")
    return xff.split(",")[0].strip() if xff else (request.client.host if request.client else "unknown")


_FEEDBACK_RATE: dict[str, float] = {}


@api_router.post("/feedback")
async def submit_feedback(payload: FeedbackPayload, request: Request):
    ip = _client_ip(request)
    now = time.time()
    last = _FEEDBACK_RATE.get(ip, 0)
    if now - last < 20:  # 20s between submissions per IP
        raise HTTPException(429, "Please wait a moment before sending another feedback")
    _FEEDBACK_RATE[ip] = now
    is_spam, reason = _detect_spam(payload.message)
    doc = {
        "id": str(uuid.uuid4()),
        "page": payload.page.strip(),
        "message": payload.message.strip(),
        "email": (payload.email or "").strip() or None,
        "rating": payload.rating,
        "ip": ip,
        "user_agent": request.headers.get("user-agent", "")[:300],
        "status": "new",  # new | in_progress | on_hold | done
        "assigned_to": None,
        "notes": [],
        "spam": bool(is_spam),
        "spam_reason": reason if is_spam else None,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.feedback.insert_one(doc)
    return {"status": "received"}


@api_router.get("/admin/feedback")
async def list_feedback(current=Depends(require_permission("messages"))):
    docs = await db.feedback.find({"spam": {"$ne": True}}, {"_id": 0}).sort("created_at", -1).to_list(500)
    return docs


@api_router.patch("/admin/feedback/{fid}")
async def update_feedback(fid: str, patch: dict, current=Depends(require_permission("messages"))):
    allowed = {"status", "assigned_to"}
    upd = {k: v for k, v in (patch or {}).items() if k in allowed}
    if not upd:
        raise HTTPException(400, "Nothing to update")
    upd["updated_at"] = datetime.now(timezone.utc).isoformat()
    res = await db.feedback.update_one({"id": fid}, {"$set": upd})
    if res.matched_count == 0:
        raise HTTPException(404, "Feedback not found")
    await _log_activity(current.get("email"), "feedback.update", fid, upd)
    return {"status": "updated"}


@api_router.post("/admin/feedback/{fid}/notes")
async def add_feedback_note(fid: str, payload: dict, current=Depends(require_permission("messages"))):
    text = (payload or {}).get("text", "").strip()
    if not text or len(text) > 2000:
        raise HTTPException(400, "Invalid note text")
    note = {"id": str(uuid.uuid4()), "text": text, "by": current.get("email"), "at": datetime.now(timezone.utc).isoformat()}
    res = await db.feedback.update_one({"id": fid}, {"$push": {"notes": note}})
    if res.matched_count == 0:
        raise HTTPException(404, "Feedback not found")
    return note


# ---- Cybersecurity CMS (blocked IPs / requests) ----
@api_router.get("/admin/cybersecurity/blocks")
async def list_cybersec_blocks(limit: int = 300, current=Depends(require_permission("cybersecurity"))):
    docs = await db.cybersec_blocks.find({}, {"_id": 0}).sort("created_at", -1).to_list(min(limit, 1000))
    # Enrich with manual-block status by IP
    ips = list({d.get("ip") for d in docs if d.get("ip")})
    manual = {}
    if ips:
        async for m in db.cybersec_manual_blocks.find({"ip": {"$in": ips}}, {"_id": 0}):
            manual[m["ip"]] = m
    for d in docs:
        d["ip_manually_blocked"] = bool(manual.get(d.get("ip"), {}).get("active"))
    return docs


@api_router.post("/admin/cybersecurity/blocks/{block_id}/unblock")
async def unblock_block(block_id: str, current=Depends(require_permission("cybersecurity"))):
    """Mark this block record as unblocked. Also lifts manual block on its IP."""
    doc = await db.cybersec_blocks.find_one({"id": block_id}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Block not found")
    await db.cybersec_blocks.update_one(
        {"id": block_id},
        {"$set": {"unblocked": True, "unblocked_at": datetime.now(timezone.utc).isoformat(), "unblocked_by": current.get("email")}},
    )
    # Also deactivate manual-block for this IP if any
    if doc.get("ip"):
        await db.cybersec_manual_blocks.update_many({"ip": doc["ip"]}, {"$set": {"active": False}})
    await _log_activity(current.get("email"), "cybersec.unblock", block_id, {"ip": doc.get("ip")})
    return {"status": "unblocked"}


@api_router.post("/admin/cybersecurity/blocks/{block_id}/reblock")
async def reblock_block(block_id: str, current=Depends(require_permission("cybersecurity"))):
    """Reinstate the block record + add/activate a manual block entry on its IP."""
    doc = await db.cybersec_blocks.find_one({"id": block_id}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Block not found")
    await db.cybersec_blocks.update_one(
        {"id": block_id},
        {"$set": {"unblocked": False, "reblocked_at": datetime.now(timezone.utc).isoformat(), "reblocked_by": current.get("email")}},
    )
    if doc.get("ip"):
        await db.cybersec_manual_blocks.update_one(
            {"ip": doc["ip"]},
            {"$set": {
                "ip": doc["ip"],
                "active": True,
                "reason": "manual",
                "by": current.get("email"),
                "at": datetime.now(timezone.utc).isoformat(),
            }},
            upsert=True,
        )
    await _log_activity(current.get("email"), "cybersec.reblock", block_id, {"ip": doc.get("ip")})
    return {"status": "reblocked"}


@api_router.get("/admin/cybersecurity/stats")
async def cybersec_stats(current=Depends(require_permission("cybersecurity"))):
    """Daily block counts for the last 30 days + reason breakdown for the chart."""
    now = datetime.now(timezone.utc)
    since = (now - timedelta(days=30)).isoformat()
    docs = await db.cybersec_blocks.find({"created_at": {"$gte": since}}, {"_id": 0, "created_at": 1, "reason": 1, "ip": 1}).to_list(20000)
    by_day: dict[str, int] = {}
    by_reason: dict[str, int] = {}
    unique_ips: set[str] = set()
    for d in docs:
        try:
            day = d["created_at"][:10]
        except Exception:
            continue
        by_day[day] = by_day.get(day, 0) + 1
        r = d.get("reason") or "unknown"
        by_reason[r] = by_reason.get(r, 0) + 1
        if d.get("ip"):
            unique_ips.add(d["ip"])
    daily = [{"day": k, "count": v} for k, v in sorted(by_day.items())]
    reasons = [{"reason": k, "count": v} for k, v in sorted(by_reason.items(), key=lambda x: -x[1])]
    return {"total_30d": len(docs), "unique_ips_30d": len(unique_ips), "daily": daily, "reasons": reasons}


async def _can_view_message(msg: dict, role: str) -> bool:
    """Return True if `role` may view this contact_message given the
    per-mailbox `allowed_roles` policy. Web-form messages (no mailbox
    link) are visible to anyone with `messages` permission. super_admin
    always wins. Used to gate direct-detail-URL access."""
    if role == "super_admin":
        return True
    mbox_id = (msg.get("imap_source") or {}).get("mailbox_id") or msg.get("source_mailbox_id")
    if not mbox_id:
        return True  # web-form message — no mailbox link, always visible
    mb = await db.mailboxes.find_one({"id": mbox_id}, {"allowed_roles": 1})
    if not mb:
        return True  # mailbox was deleted — don't lock out legit users
    roles = mb.get("allowed_roles") or []
    return not roles or role in roles


# ---- CMS sidebar counters (unresolved-badge numbers) ----
@api_router.get("/admin/counters")
async def cms_counters(current=Depends(require_admin)):
    # Only count "open" items that need attention.
    messages_new = await db.contact_messages.count_documents({"status": {"$in": [None, "new", "in_progress", "on_hold"]}})
    # Fallback for legacy records without a status field
    if messages_new == 0:
        messages_new = await db.contact_messages.count_documents({"status": {"$exists": False}})
    portal_pending = await db.portal_registrations.count_documents({"status": "pending"})
    reviews_pending = await db.reviews.count_documents({"approved": False})
    feedback_new = await db.feedback.count_documents({"status": {"$in": [None, "new", "in_progress", "on_hold"]}, "spam": {"$ne": True}})
    handoffs_pending = await db.chat_handoffs.count_documents({"acknowledged": False})
    cybersec_new_24h = await db.cybersec_blocks.count_documents({
        "unblocked": {"$ne": True},
        "created_at": {"$gte": (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()},
    })
    return {
        "messages": messages_new,
        "portal": portal_pending,
        "reviews": reviews_pending,
        "feedback": feedback_new,
        "handoffs": handoffs_pending,
        "cybersecurity": cybersec_new_24h,
        "virus_scanner": await db.virus_scans.count_documents({"acknowledged": {"$ne": True}}),
    }


# ---- Contact-message status/notes (CMS) ----
@api_router.patch("/admin/contact/{msg_id}")
async def patch_contact_status(msg_id: str, patch: dict, current=Depends(require_permission("messages"))):
    allowed = {"status", "assigned_to", "priority", "spam"}
    upd = {k: v for k, v in (patch or {}).items() if k in allowed}
    if not upd:
        raise HTTPException(400, "Nothing to update")
    upd["updated_at"] = datetime.now(timezone.utc).isoformat()
    res = await db.contact_messages.update_one({"id": msg_id}, {"$set": upd})
    if res.matched_count == 0:
        raise HTTPException(404, "Message not found")
    await _log_activity(current.get("email"), "message.update", msg_id, upd)
    return {"status": "updated"}


@api_router.post("/admin/contact/{msg_id}/notes")
async def add_contact_note(msg_id: str, payload: dict, current=Depends(require_permission("messages"))):
    text = (payload or {}).get("text", "").strip()
    if not text or len(text) > 2000:
        raise HTTPException(400, "Invalid note text")
    note = {"id": str(uuid.uuid4()), "text": text, "by": current.get("email"), "at": datetime.now(timezone.utc).isoformat()}
    res = await db.contact_messages.update_one(
        {"id": msg_id},
        [{"$set": {"notes": {"$concatArrays": [{"$ifNull": ["$notes", []]}, [note]]}}}],
    )
    if res.matched_count == 0:
        raise HTTPException(404, "Message not found")
    return note


# ---- Ticket Threads CMS: single message detail + replies + attachments ----
@api_router.get("/admin/contact/{msg_id}")
async def get_contact_message(msg_id: str, current=Depends(require_permission("messages"))):
    doc = await db.contact_messages.find_one({"id": msg_id}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Message not found")
    if not await _can_view_message(doc, current.get("role")):
        # 404 (not 403) so we don't leak the fact that the id exists.
        raise HTTPException(404, "Message not found")
    # Strip heavy base64 payload from attachments; keep metadata only
    if doc.get("attachments"):
        doc["attachments"] = [
            {k: v for k, v in a.items() if k != "data_b64"} for a in doc["attachments"]
        ]
    return doc


class ReplyPayload(BaseModel):
    body: str = Field(..., min_length=1, max_length=10000)
    subject: Optional[str] = Field(None, max_length=200)
    send_email: bool = True


@api_router.post("/admin/contact/{msg_id}/reply")
async def reply_contact_message(msg_id: str, payload: ReplyPayload, current=Depends(require_permission("messages"))):
    doc = await db.contact_messages.find_one({"id": msg_id})
    if not doc:
        raise HTTPException(404, "Message not found")
    now_iso = datetime.now(timezone.utc).isoformat()
    # Ensure the message has a ticket_ref (auto-heal legacy records)
    tkt_ref = doc.get("ticket_ref") or _new_ticket_ref()
    if not doc.get("ticket_ref"):
        await db.contact_messages.update_one({"id": msg_id}, {"$set": {"ticket_ref": tkt_ref}})
        doc["ticket_ref"] = tkt_ref
    orig_subject = (doc.get("subject") or "PearBlue").strip()
    # Prefix subject with #TKT-xxx so incoming email replies stay threaded
    default_subject = f"[#{tkt_ref}] Re: {orig_subject}" if not orig_subject.startswith("[#TKT-") else orig_subject
    subject = (payload.subject or default_subject).strip()[:200]
    reply = {
        "id": str(uuid.uuid4()),
        "direction": "out",  # admin -> client
        "author": current.get("email"),
        "body": payload.body.strip(),
        "subject": subject,
        "at": now_iso,
        "email_sent": False,
    }
    # Send email via Resend if configured and requested
    if payload.send_email and RESEND_API_KEY and doc.get("email"):
        html_body = (
            "<div style='font-family:Arial,sans-serif;max-width:600px;margin:0 auto;color:#0A192F;'>"
            "<div style='background:#02C0FF;color:#fff;padding:20px;border-radius:12px 12px 0 0;'>"
            f"<h2 style='margin:0;'>PearBlue — {_html.escape(subject)}</h2></div>"
            "<div style='background:#fff;padding:24px;'>"
            f"<div style='white-space:pre-wrap;line-height:1.55;'>{_html.escape(payload.body).replace(chr(10), '<br/>')}</div>"
            "<hr style='margin:24px 0;border:none;border-top:1px solid #eee;'/>"
            f"<p style='font-size:12px;color:#666;'>Beantwoord dit e-mailbericht om verder te reageren.<br/>Referentie: #{tkt_ref}</p>"
            "</div></div>"
        )
        ok = await _send_email(doc["email"], subject, html_body, reply_to=SENDER_EMAIL)
        reply["email_sent"] = bool(ok)
    await db.contact_messages.update_one(
        {"id": msg_id},
        [{"$set": {
            "replies": {"$concatArrays": [{"$ifNull": ["$replies", []]}, [reply]]},
            "updated_at": now_iso,
            "status": {"$cond": [{"$eq": ["$status", "done"]}, "done", "in_progress"]},
        }}],
    )
    await _log_activity(current.get("email"), "message.reply", msg_id, {"email_sent": reply["email_sent"]})
    return reply


@api_router.post("/admin/contact/{msg_id}/attachments")
async def upload_contact_attachment(msg_id: str, file: UploadFile = File(...), current=Depends(require_permission("messages"))):
    doc = await db.contact_messages.find_one({"id": msg_id}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Message not found")
    raw = await file.read()
    if len(raw) > 20 * 1024 * 1024:
        raise HTTPException(413, "File too large (>20 MB)")
    attach = {
        "id": str(uuid.uuid4()),
        "name": file.filename or "file",
        "mime": file.content_type or "application/octet-stream",
        "size": len(raw),
        "data_b64": base64.b64encode(raw).decode("ascii"),
        "by": current.get("email"),
        "at": datetime.now(timezone.utc).isoformat(),
    }
    await db.contact_messages.update_one(
        {"id": msg_id},
        [{"$set": {"attachments": {"$concatArrays": [{"$ifNull": ["$attachments", []]}, [attach]]}}}],
    )
    # Do not return the base64 payload back in the response (keep it small)
    return {"id": attach["id"], "name": attach["name"], "mime": attach["mime"], "size": attach["size"], "by": attach["by"], "at": attach["at"]}


@api_router.get("/admin/contact/{msg_id}/attachments/{attach_id}")
async def download_contact_attachment(msg_id: str, attach_id: str, current=Depends(require_permission("messages"))):
    doc = await db.contact_messages.find_one({"id": msg_id}, {"attachments": 1})
    if not doc:
        raise HTTPException(404, "Message not found")
    att = next((a for a in (doc.get("attachments") or []) if a.get("id") == attach_id), None)
    if not att or not att.get("data_b64"):
        raise HTTPException(404, "Attachment not found")
    try:
        raw = base64.b64decode(att["data_b64"])
    except Exception:
        raise HTTPException(500, "Attachment corrupt")
    return Response(
        content=raw,
        media_type=att.get("mime") or "application/octet-stream",
        headers={"Content-Disposition": f"attachment; filename=\"{att.get('name', 'file')}\""},
    )


@api_router.delete("/admin/contact/{msg_id}/attachments/{attach_id}")
async def delete_contact_attachment(msg_id: str, attach_id: str, current=Depends(require_permission("messages"))):
    res = await db.contact_messages.update_one({"id": msg_id}, {"$pull": {"attachments": {"id": attach_id}}})
    if res.matched_count == 0:
        raise HTTPException(404, "Message not found")
    return {"status": "deleted"}


# ---- Inline attachment preview (streams the raw bytes without a "download" filename header) ----
@api_router.get("/admin/contact/{msg_id}/attachments/{attach_id}/preview")
async def preview_contact_attachment(msg_id: str, attach_id: str, current=Depends(require_permission("messages"))):
    doc = await db.contact_messages.find_one({"id": msg_id}, {"attachments": 1})
    if not doc:
        raise HTTPException(404, "Message not found")
    att = next((a for a in (doc.get("attachments") or []) if a.get("id") == attach_id), None)
    if not att or not att.get("data_b64"):
        raise HTTPException(404, "Attachment not found")
    try:
        raw = base64.b64decode(att["data_b64"])
    except Exception:
        raise HTTPException(500, "Attachment corrupt")
    return Response(
        content=raw,
        media_type=att.get("mime") or "application/octet-stream",
        headers={"Content-Disposition": f"inline; filename=\"{att.get('name', 'file')}\""},
    )


# ---- Reply templates (CRUD) — used by the Ticket Threads CMS quick-insert dropdown ----
class ReplyTemplate(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str = Field(..., min_length=1, max_length=120)
    body: str = Field(..., min_length=1, max_length=5000)
    lang: Optional[str] = "nl"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    created_by: Optional[str] = None


class ReplyTemplateCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)
    body: str = Field(..., min_length=1, max_length=5000)
    lang: Optional[str] = "nl"


@api_router.get("/admin/reply-templates")
async def list_reply_templates(current=Depends(require_permission("messages"))):
    items = await db.reply_templates.find({}, {"_id": 0}).sort("title", 1).to_list(200)
    return items


@api_router.post("/admin/reply-templates", response_model=ReplyTemplate)
async def create_reply_template(payload: ReplyTemplateCreate, current=Depends(require_permission("messages"))):
    tpl = ReplyTemplate(**payload.model_dump(), created_by=current.get("email"))
    await db.reply_templates.insert_one(tpl.model_dump(mode="json"))
    return tpl


@api_router.patch("/admin/reply-templates/{tid}")
async def update_reply_template(tid: str, payload: ReplyTemplateCreate, current=Depends(require_permission("messages"))):
    upd = payload.model_dump()
    res = await db.reply_templates.update_one({"id": tid}, {"$set": upd})
    if res.matched_count == 0:
        raise HTTPException(404, "Template not found")
    return {"status": "updated"}


@api_router.delete("/admin/reply-templates/{tid}")
async def delete_reply_template(tid: str, current=Depends(require_permission("messages"))):
    res = await db.reply_templates.delete_one({"id": tid})
    if res.deleted_count == 0:
        raise HTTPException(404, "Template not found")
    return {"status": "deleted"}




# ---- Bulk actions for messages ----
class BulkIds(BaseModel):
    ids: List[str]


@api_router.delete("/admin/contact/{msg_id}")
async def delete_contact_message(msg_id: str, current=Depends(require_permission("messages"))):
    """Delete one contact message. If the message originated from an IMAP
    sync (has `imap_source`), the underlying mail is also moved to the
    account's Trash folder — completing the CMS → mailbox side of the
    2-way sync."""
    from imap_parser import move_contact_message_to_imap_trash  # local import — keeps top-level imports minimal
    doc = await db.contact_messages.find_one({"id": msg_id})
    if not doc:
        raise HTTPException(404, "Message not found")
    imap_result = None
    if doc.get("imap_source"):
        try:
            imap_result = await move_contact_message_to_imap_trash(db, doc, dec_secret)
        except Exception as e:  # pragma: no cover — defensive
            logger.warning(f"IMAP move-to-trash for msg {msg_id} failed: {e}")
            imap_result = {"moved": 0, "method": "exception", "error": str(e)}
    await db.contact_messages.delete_one({"id": msg_id})
    await db.contact_message_replies.delete_many({"parent_id": msg_id})
    # Drop the ingest breadcrumb so a full re-sync doesn't resurrect this ticket.
    await db.imap_ingested.delete_many({"$or": [{"matched_id": msg_id}, {"matched_parent_id": msg_id}]})
    await _log_activity(current.get("email"), "message.delete", msg_id, {"imap": imap_result})
    return {"status": "deleted", "imap": imap_result}


@api_router.post("/admin/contact/bulk-delete")
async def bulk_delete_contacts(payload: BulkIds, current=Depends(require_permission("messages"))):
    if not payload.ids:
        return {"deleted": 0}
    from imap_parser import move_contact_message_to_imap_trash  # local import
    # Fetch first so we can mirror IMAP deletes BEFORE we lose the source pointer.
    docs = await db.contact_messages.find({"id": {"$in": payload.ids}}).to_list(len(payload.ids))
    imap_stats = {"moved": 0, "attempted": 0, "no_source": 0}
    for d in docs:
        if not d.get("imap_source"):
            imap_stats["no_source"] += 1
            continue
        imap_stats["attempted"] += 1
        try:
            r = await move_contact_message_to_imap_trash(db, d, dec_secret)
            imap_stats["moved"] += int(r.get("moved") or 0)
        except Exception as e:  # pragma: no cover — defensive
            logger.warning(f"IMAP move-to-trash (bulk) for {d.get('id')} failed: {e}")
    res = await db.contact_messages.delete_many({"id": {"$in": payload.ids}})
    await db.contact_message_replies.delete_many({"parent_id": {"$in": payload.ids}})
    await db.imap_ingested.delete_many({"$or": [
        {"matched_id": {"$in": payload.ids}},
        {"matched_parent_id": {"$in": payload.ids}},
    ]})
    await _log_activity(current.get("email"), "messages.bulk_delete", None, {"count": res.deleted_count, "imap": imap_stats})
    return {"deleted": res.deleted_count, "imap": imap_stats}


@api_router.post("/admin/contact/delete-all-spam")
async def delete_all_spam(current=Depends(require_permission("messages"))):
    res = await db.contact_messages.delete_many({"spam": True})
    await _log_activity(current.get("email"), "messages.delete_spam", None, {"count": res.deleted_count})
    return {"deleted": res.deleted_count}


# ---- Assignees (users assignable to items) ----
_ASSIGNABLE_ROLES = {"super_admin", "admin", "beheerder", "moderator", "chat_support", "crm"}


@api_router.get("/admin/assignees")
async def list_assignees(current=Depends(require_admin)):
    admins = await db.admins.find(
        {"role": {"$in": list(_ASSIGNABLE_ROLES)}},
        {"_id": 0, "password_hash": 0},
    ).to_list(200)
    return sorted(
        [{
            "email": a.get("email"),
            "display_name": a.get("display_name"),
            "first_name": a.get("first_name") or "",
            "last_name": a.get("last_name") or "",
            "role": a.get("role", "admin"),
            "profile_picture": a.get("profile_picture") or "",
        } for a in admins if a.get("email")],
        key=lambda x: x["email"],
    )


# ---- Verified captchas counter (public POST) ----
@api_router.post("/telemetry/captcha-verified")
async def telemetry_captcha_verified(request: Request):
    """Public — the LocalCaptcha component pings this every time a human successfully ticks."""
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "unknown").split(",")[0].strip()
    # Dedupe: only one per IP per hour to avoid inflation
    key = f"captcha:{ip}"
    now = time.time()
    hits = [t for t in _PUB_RATE[key] if now - t < 3600]
    if len(hits) >= 10:
        return {"ok": False}
    hits.append(now)
    _PUB_RATE[key] = hits
    await db.cybersec_captchas.insert_one({"ip": ip, "at": datetime.now(timezone.utc).isoformat()})
    return {"ok": True}


@api_router.get("/admin/cybersecurity/captcha-stats")
async def captcha_stats(current=Depends(require_permission("cybersecurity"))):
    since = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    docs = await db.cybersec_captchas.find({"at": {"$gte": since}}, {"_id": 0, "at": 1}).to_list(20000)
    by_day: dict[str, int] = {}
    for d in docs:
        try:
            k = d["at"][:10]
            by_day[k] = by_day.get(k, 0) + 1
        except Exception:
            continue
    return {"total_30d": len(docs), "daily": [{"day": k, "count": v} for k, v in sorted(by_day.items())]}


# ---- Changelog ----
@api_router.get("/changelog")
async def public_changelog():
    """Public JSON of released versions.

    Semver-like schema for a Beta site:
      * X.0.0-Beta  → Major release (large batch of features / architecture)
      * 0.X.0-Beta  → Feature release (a themed feature set — content, calc, security)
      * 0.0.X-Beta  → Minor release (bug-fix / copy-tweak / polish)

    v1.0 will be the official launch, dropping the -Beta suffix.
    """
    entries = [
        {
            "version": "0.8.7-Beta",
            "date": "2026-12-09",
            "type": "feature",
            "highlights": [
                "🤖 **AI & Automatisering als 4e dienst** — eigen tab op de prijslijst + sectie op de Diensten-pagina. Incl. AI-gedreven website met koppelingen & automatiseringen op basis van **Pear Credits**, eigen AI-assistent, **AI Domotica** en maatwerk AI-applicaties. Prijslijst gevuld (o.a. Pear Credits €29–149/mnd)",
                "🔒 **Geheime video/fotografie-prijslijst** — op `/video-prijslijst?key=…` (niet in navigatie, noindex). Voor onderlinge klant-afspraken, niet publiek",
            ],
        },
        {
            "version": "0.8.6-Beta",
            "date": "2026-12-09",
            "type": "feature",
            "highlights": [
                "🗂️ **Hosting & Domeinen in de prijslijst als platte lijst** — zonder bestellen/betalen knoppen. Zoals gevraagd: prijzen gewoon getoond (incl. btw), registratie/klaarzetten gebeurt via ons registrar-account, niet via publieke checkout",
            ],
        },
        {
            "version": "0.8.5-Beta",
            "date": "2026-12-09",
            "type": "feature",
            "highlights": [
                "☁️ **Domein-beschikbaarheid nu op échte OpenProvider-registerdata** (was RDAP). `/api/domains/check` gebruikt de OpenProvider-reseller-API (`/v1/domains/check`) via de reseller-account (beheer@pearblue.nl); RDAP blijft fallback. Geverifieerd: login OK (reseller 332604), status `free`/`taken` live",
                "🔐 OpenProvider-credentials staan als geheime env (OPR_USERNAME / OPR_PASSWORD) op de Render-backend; tokens (48u) worden per cold start gecachet",
            ],
        },
        {
            "version": "0.8.4-Beta",
            "date": "2026-12-09",
            "type": "feature",
            "highlights": [
                "💳 **Maandelijkse incasso voor domeinen.** Klant kiest bij registratie tussen **direct betalen** (eenmalig) of **maandelijkse incasso** (doorlopende SEPA-machtiging). Bij incasso betaat PearBlue de jaarlijkse registerkost vooruit en schrijft de klant automatisch elke maand (jaarbedrag/12) af via Stripe-abonnement",
                "🔁 Backend: `POST /api/domains/subscribe` (Stripe Subscription, SEPA direct debit), maandprijs per TLD als terugkerende Stripe-price, `domain_subs`-collectie; webhook registreert betaalde incasso's + subscription-id",
                "📅 Voorbeeld .nl: €6,95/jaar direct → €0,58/mnd bij incasso",
            ],
        },
        {
            "version": "0.8.3-Beta",
            "date": "2026-12-09",
            "type": "feature",
            "highlights": [
                "🏷️ **Domeinprijzen herzien op basis van échte inkoop** (SIDN/Openprovider, nov 2026) — nu als verkoopprijs **incl. btw** en onder Strato. `.nl €6,95/jaar` (was €9,95; Strato €7,20), `.de €6,95`, `.eu €7,95`, `.be €8,95`, `.com €14,95`, `.org €14,95`, `.net €15,95`, `.io €55`",
                "🗑️ `.info` vervallen (verlengingsprijs ~€23 → verliesmaker)",
                "💰 Marge ~20–30% boven wholesale-kostprijs (inkoop .nl ~€4,50–5,10 incl. btw)",
            ],
        },
        {
            "version": "0.8.2-Beta",
            "date": "2026-12-09",
            "type": "feature",
            "highlights": [
                "🌐 **Nieuwe pagina: interactieve domein-checker** (`/domeinen`, Strato-stijl). Typ een naam en zie **live** welke extensies (.nl, .com, .net, .be, .eu, .org, .info, .de, .io) nog vrij of bezet zijn — via registry RDAP, dus échte realtime data",
                "🛒 Beschikbaar domein → kies termijn (1/2/5 jaar) → direct betalen via Stripe. De order (`domain_orders`) wordt met domein + termijn + betaalstatus geregistreerd; registratie wordt kort na betaling uitgevoerd (handmatig zolang er nog geen registrar-reseller-API is — zodra die staat, wordt het automatisch)",
                "🔗 De 'Domeinen'-kaart op de prijslijst linkt nu door naar de checker",
            ],
        },
        {
            "version": "0.8.1-Beta",
            "date": "2026-12-09",
            "type": "feature",
            "highlights": [
                "📝 **Activatie-stap bij betaling.** Voor \"Betaal nu\" vult de klant eerst in wát er live moet: **domein/subdomein**, **onderwerp/soort site** en/of **mailboxadressen** (per plan). Die gegevens staan na betaling in de order (`hosting_orders`) én in de Stripe-metadata, zodat wij precies weten wát te activeren — géén dubbele offerte-rondes meer",
                "🔒 Bij betaling zonder activatiegegevens weigert de checkout (422) — geen schimmige betalingen meer zonder context",
                "🎯 Domeinen blijven nog \"vanaf\"-prijs (TLD-verschil); TLD-keuzer volgt later",
            ],
        },
        {
            "version": "0.8.0-Beta",
            "date": "2026-12-09",
            "type": "feature",
            "highlights": [
                "💳 **Zelfservice betalen — géén offerte nodig.** Op de prijslijst staat nu een **Betaal nu**-knop op Simple Hosting, Classic Webhosting, Mail hosting en de bundel. De klant betaalt direct via een **Stripe-venster** (iDEAL/card), en de betaling wordt automatisch geregistreerd",
                "🔒 Flow: klant klikt Betaal → Stripe checkout → na succes een **bevestigingsbanner** op de pagina en een `hosting_orders`-record gemarkeerd als betaald via de webhook. Backend-endpoints: `POST /api/hosting/checkout`, `GET /api/hosting/status/{session_id}`",
                "🎯 Domeinen zijn nog niet automatisch betaalbaar (prijs verschilt per TLD) — daar volgt later een TLD-keuzer",
            ],
        },
        {
            "version": "0.7.9-Beta",
            "date": "2026-12-09",
            "type": "feature",
            "highlights": [
                "☁️ **Hosting & Domeinen-sectie op de prijslijst** — nieuwe abonnementen naast de projectprijzen: **Simple Hosting** (€4,95/mnd, snelle site op ons Vercel/Render-platform), **Classic Webhosting** (€5,95/mnd, PHP/CMS/webruimte), **Mail hosting** (vanaf €2,95/mnd, tot 5 mailboxen, IMAP als optie) en **Domeinen** (alle TLD's vanaf €9,95/jaar)",
                "🔗 **Bundelkorting −20%** op Simple Hosting + Mail (€4,95 + €3,95 = €8,90 → €6,95/mnd) — met CTA naar de contactpagina",
                "🎨 Vier uitgelichte kaarten (NL/EN) boven de bestaande project-prijslijst, met prijs per mnd/jaar en beknopte feature-lijstjes. Prijzen zijn ingebakken constanten — makkelijk aan te passen zonder de opmaak te raken",
            ],
        },
        {
            "version": "0.7.8-Beta",
            "date": "2026-12-09",
            "type": "feature",
            "highlights": [
                "🔗 **Sneak-peek links** — in CMS → Site instellingen → Engineering-tab kun je nu een **tijdgebonden voorvertoningslink** genereren (geldig 1, 2, 4, 8, 16, 24 of 48 uur) waarmee iemand de echte site kan bekijken, ook terwijl deze op **Binnenkort of Onderhoud** staat. Bijvoorbeeld om een klant een sneak-peek te geven vóór de officiële lancering",
                "⏱️ Elke link vervalt automatisch na de gekozen uren en is elk moment in te trekken. Beheerders zien alle actieve links (met vervaltijd en notitie) in de Engineering-tab en kunnen ze kopiëren of intrekken",
                "🔀 Werkwijze: link = `/?peek=<token>`. Bezoekers met een geldige link passeren de maintenance-toegangspoort; zodra de status Live is is de poort gewoon open voor iedereen. Vervallen of ingetrokken tokens stoppen direct",
                "🧪 Tests: `tests/test_sneak_peek.py` — auth-guard, geldige duur, publieke gate (`peek_valid`), lijst + intrekken + dubbele intrekking",
            ],
        },
        {
            "version": "0.7.7-Beta",
            "date": "2026-02-16",
            "type": "feature",
            "highlights": [
                "💶 **CMS-driven prijslijst** — alle 61 prijs-items (Website 30, ICT 17, Cybersecurity 14) staan nu in MongoDB en zijn bewerkbaar via CMS → Site instellingen → Prijslijst-tab. Toevoegen, bewerken en verwijderen werkt direct door in de publieke `/prijslijst` én de calculator",
                "📥 **ICT-prijzen uit `ict_diensten_prijzen_v8.xlsx`** geïmporteerd — 17 nieuwe items over Infrastructure, Netwerk, Cloud, Backup, Boekhouding en Nazorg/SLA (Veeam €1500, Rubrik €1200/mnd, Server-installatie €3500, Netwerk-audit €300, Monitoring €5/machine/mnd, IT-strategie €200, PM €90/u, …)",
                "🛡️ **Cybersecurity-prijzen uit `cybersecurity_prijslijst_definitief.xlsx`** — 14 items incl. de Bitdefender GravityZone endpoint agent (€5/machine/mnd) met een **10-staps volumekorting-ladder** (10-19 → −€0,10, 20-29 → −€0,20 … 100+ → −€1,00) en optionele Nazorg SLA +€3/machine/mnd",
                "🧮 **Calculator machine-input met live volumekorting** — vul aantal machines in, calculator toont automatisch de effectieve prijs (bv. 15 machines → €4,90/mnd × 15 = €73,50/mnd, 100 machines → €4,00/mnd × 100 = €400/mnd). Werkt zowel maandtotalen als combi-totalen door",
                "🎛️ **CMS UI**: 3-way service picker (Website/ICT Services/Cybersecurity) met totaal-badges, per-categorie inklap met `+ add`, inline volumekorting-tabel-editor, live cache-invalidatie zodat publieke site zonder refresh de nieuwe prijzen ziet",
                "🧪 Tests: `tests/test_iteration45.py` — 8/8 pass (seed shape, ICT Excel import, cyber volume tiers, CRUD, unit whitelist, min>max validatie, volume-tiers create)",
            ],
        },
        {
            "version": "0.7.6-Beta",
            "date": "2026-02-15",
            "type": "feature",
            "highlights": [
                "🗺️ **Bedrijfs-tijdlijn op /over-ons** — nieuwe visuele roadmap onder onze waarden: pear-groene stippen voor behaalde doelen (met ✓ vinkje), gestreepte transparante stippen voor toekomstplannen. Doorlopende horizontale rail met solide→dashed overgang zodra 'gepland' begint",
                "🌱 **5 seed-doelen**: Website LIVE (behaald), Live Website Builder (Q3 2026), PearPhone met aankoppelbare controllers (2027), PearTab (2027), Pear OS (2028) — precies zoals gevraagd",
                "🛠️ **CMS 'Roadmap' tab** in Site instellingen — voeg items toe/bewerk/verwijder met 25-icoontjes picker (Globe, Wand2, Smartphone, Tablet, Cpu, Gamepad2, Rocket, ShieldCheck, Trophy, en meer), NL/EN titel + beschrijving, status (Behaald/Gepland), datumlabel en volgorde. Up/Down knoppen voor snelle reorder",
                "🔌 Endpoints: `GET /api/site/roadmap` (public), `GET /api/site/roadmap-icons` (whitelist), `GET|POST|PATCH|DELETE /api/admin/roadmap` + `PUT /api/admin/roadmap/reorder`",
                "🧪 Tests: `tests/test_iteration44.py` — 7/7 pass (seed shape, icon whitelist, full CRUD cycle, reorder, bad-icon rejection)",
            ],
        },
        {
            "version": "0.7.5-Beta",
            "date": "2026-02-15",
            "type": "feature",
            "highlights": [
                "🔎 **Globale CMS-zoekbalk** in de zijbalk — zoek berichten, tickets, portaal-aanvragen, reviews en feedback in één debounce-dropdown. Ticket-referentie shortcut (bv. `TKT-D4YJ1L`) + kind-chips + click-to-navigate naar de juiste detailpagina",
                "🔔 **Live toast-notificaties** — zodra er tijdens de silent-poll nieuwe berichten/portaal-aanvragen/reviews/feedback of cybersecurity-events binnenkomen, verschijnt een subtiele Sonner-toast met delta-aantal + 'Open'-actie (NL/EN)",
                "📊 **Books-autopilot weekrapport** — nieuwe kaart op /admin/reviews met totalen (verstuurd/overgeslagen/fouten), aflever-ratio, per-dag sparkline en de laatste 5 fouten. Endpoint `GET /api/admin/reviews/books-autopilot-weekly?days=7` (clamp 1..90)",
                "🧩 **Server modularisatie Fase 1** — 18 Pydantic-modellen en `new_ticket_ref()` verhuisd naar `/app/backend/models.py`. `server.py` van 3753 → 3664 regels; backwards-compatible import in de bestaande routes",
                "🧪 Tests: `tests/test_iteration43.py` — 8/8 pass (search shape+auth, weekly clamp, models round-trip)",
            ],
        },
        {
            "version": "0.7.4-Beta",
            "date": "2026-02-15",
            "type": "fix",
            "highlights": [
                "🎯 **CMS Silent Polling** — geen state-reset meer! Alle achtergrond-polls (berichten 15s, analytics 15s, sidebar 30s, priority-alerts 60s) gebruiken nu de nieuwe `useSilentPolling` hook",
                "Hook garandeert: (1) nooit `loading=true` tijdens polls, (2) skipt de tick als de gebruiker in een input/select/textarea zit, (3) skipt bij verborgen tab, (4) re-rendert alleen als de JSON payload daadwerkelijk verandert (hash-diff)",
                "Getest via Playwright: bericht-accordion open, dropdown gefocust en notitie getypt → 18s wachten → tekst blijft staan, dropdowns blijven geselecteerd, accordion blijft open",
                "Geen meer verlies van typing / dropdowns / checkboxes elke 15s tijdens beheerwerk",
            ],
        },
        {
            "version": "0.7.3-Beta",
            "date": "2026-02-14",
            "type": "feature",
            "highlights": [
                "📩 **IMAP notification discovery log** — parser logt elk nieuw subject-prefix één keer (WARNING) zodat we automatisch zien welke notificatietypes nog een specifieke regex verdienen, zonder logspam",
                "🎫 **Auto-ticket deduplicatie window** — inkomende klantmails van hetzelfde adres met eenzelfde (genormaliseerde) subject binnen `AUTO_TICKET_DEDUP_HOURS` (default 24u) worden nu als reply gekoppeld i.p.v. een nieuw ticket te maken",
                "✏️ **Subject normalization** — `Re:/Fwd:/Fw:/Antw:/AW:/VS:` prefixen en `[TAG]` markers worden repeatable gestript, zodat threaded replies matchen met het origineel",
                "Bevestigd: 3 mails van `dedup-test@example.com` → 2 tickets + 1 reply (Re: prefix dedup'ed, ander onderwerp nieuw ticket)",
            ],
        },
        {
            "version": "0.7.2-Beta",
            "date": "2026-02-13",
            "type": "feature",
            "highlights": [
                "🧠 **IMAP fuzzy classifier** — herkent nu 5 uitgaande notificatiepatronen (contact/review/portaal/chat handoff/offerte-aanvraag) + generieke `[PearBlue]` fallback. Case-insensitive fuzzy name-match hangt notificatie-mails automatisch aan het originele record met bestaande `ticket_ref`",
                "🎫 **Auto-ticket vanaf externe klantmails** — inkomende mails van domeinen buiten `OWN_NOTIFICATION_DOMAINS` worden automatisch omgezet in een nieuw `contact_messages`-doc met eigen `ticket_ref`. Werkt in zowel de live-poll als de rebuild-batch",
                "🔄 **Retro-match endpoint** — `POST /api/admin/mailboxes/rebuild-matches` re-classificeert alle bestaande unmatched IMAP-ingest-rijen. Idempotent (dubbele calls doen niks). Live geverifieerd: 145 rows → 97 matched, 37 auto-tickets aangemaakt",
                "🏷️ **Frontend chips upgrade** — Mailbox-CMS toont naast de pear `#TKT-XXXXXX` chip nu een emerald chip met matched kind (contact/review/portaal/chat/nieuw ticket) + naam. Nieuwe knop 'Match bestaande opnieuw'",
                "🧪 Tests: `iteration_40.json` → backend 18/18 pytest + 100% Playwright, geen action items",
            ],
        },
        {
            "version": "0.7.1-Beta",
            "date": "2026-02-12",
            "type": "feature",
            "highlights": [
                "🔒 **MongoDB advisory-lock voor Books-autopilot** — meerdere backend-replicas hameren niet meer gelijktijdig op Zoho. TTL index op `advisory_locks.expires_at` (expireAfterSeconds=0). Manual scan bypasst de lock bewust",
                "📊 **Autopilot last-run status endpoint** — `GET /api/admin/reviews/books-autopilot-status` geeft `{at, trigger, triggered_by, scanned, invited, skipped, errors}`. Reviews-CMS toont het als groene/rode chip met timestamp, tellers en inline eerste error",
                "🇳🇱 **Zoho ACCESS_DENIED → Nederlandse hint** — foutmelding verwijst nu direct naar de refresh-token wizard met `ZohoBooks.fullaccess.all` scope",
                "⏳ **BulkTranslate countdown** — `progress.waitingSecs` telt af tijdens 429-wait, oranje progressbar en amber pill met resterende seconden",
                "👁️ **Portfolio EN-Preview toggle** — swap de lijst live naar `title_en`/`description_en`, per rij `✓ EN` of `⚠ NL fallback` badge zodat je vertalingen kunt reviewen zonder de sidebar-taal te wisselen",
            ],
        },
        {
            "version": "0.7.0-Beta",
            "date": "2026-02-11",
            "type": "major",
            "highlights": [
                "🤖 **Zoho Books Paid-Invoice Review Autopilot** — background-loop scant elke 15 min alle facturen met status `paid` uit de laatste 90 dagen. Dedupe via `review_invites.project_id` prefix `zohobooks:{invoice_id}`. Manual trigger: 'Scan Books nu'-knop in Reviews CMS",
                "🌐 **Bulk AI Translate** — nieuwe `BulkTranslateButton` met modal + live progressbar + auto-backoff bij 429. Vertaalt Portfolio (`title`→`title_en`, `description`→`description_en`) en Reviews (`quote`→`quote_en`) in één klik",
                "🎨 Publieke site (Home, Projects, FeaturedReviews, FloatingReviewTicker) toont automatisch de `_en`-versie zodra taal=EN, met NL-fallback",
                "⏱️ **429 Countdown Chip** — `AiTranslateButton` toont bij een 429 een rode chip met de resterende seconden (leest `retry_after_seconds` uit de response)",
                "✅ **Zoho Books LIVE-banner** in `/admin/financials` zodra `mocked=false`",
                "🗃️ MongoDB TTL Index op `ai_translate_hits.created_at` (120s expiry) — geen handmatige purge nodig",
            ],
        },
        {
            "version": "0.6.9-Beta",
            "date": "2026-02-11",
            "type": "feature",
            "highlights": [
                "🎉 **Zoho Books integratie LIVE bevestigd** — `org_matched: true`, `org_name: PearBlue`, `mocked: false`. Live financials-endpoint pullt nu echte facturen uit de PearBlue Zoho Books organisatie (DC EU)",
                "🧙 Wizard slaat na code→refresh_token exchange alle 4 velden (client_id + client_secret + refresh_token + org_id) in één PUT op zodat de credentials nooit uit sync raken",
                "🔍 Backend surfacet nu de echte Zoho-error string (invalid_code / invalid_grant / invalid_client) i.p.v. generieke 'no access_token'-melding",
                "📚 Belangrijk: Zoho Server-based/Client-based clients hebben géén 'Generate Code' tab — alleen **Self Client** heeft die. Wizard-instructies bijgewerkt",
            ],
        },
        {
            "version": "0.6.8-Beta",
            "date": "2026-02-10",
            "type": "feature",
            "highlights": [
                "💾 **AI Vertaal rate-limit persistent** — `ai_translate_hits` collectie vervangt in-memory dict; rate-limits overleven backend-restart en horizontal scaling",
                "🪄 **Zoho Books refresh-token wizard** — 100% self-service in de CMS: geef een fresh Self-Client `code` + `client_id/secret/dc`, backend doet de OAuth code→refresh_token exchange en haalt meteen `/organizations` op zodat je org kunt kiezen",
                "🇳🇱 Foutmeldingen zijn NL en helder ('Kon geen refresh_token krijgen: invalid_client. Genereer een nieuwe code (deze is maar 10 min geldig).')",
                "🧪 Bewezen persistent: limit=3 → 3× 200, 4× 429 → `supervisorctl restart backend` → 5e call retourneert nog steeds 429",
            ],
        },
        {
            "version": "0.6.7-Beta",
            "date": "2026-02-09",
            "type": "fix",
            "highlights": [
                "🏠 **House # label EN-fix** — Portal registration form: `House no.` i.p.v. `House #`; alle drie labels op de postcode-rij (`Postal code`, `House no.`, `Address`) hebben `whitespace-nowrap`",
                "👩 **Female avatar tab — no more beards** — DiceBear enum `facialHair=blank` bestaat niet, juiste key is `&facialHairProbability=0`. Alle 19 tegels in de Vrouwelijk-tab renderen nu gegarandeerd zonder baard/snor",
                "🛑 **AI Translate rate limit + CMS instelling** — `SiteSettings.ai_translate_limit_per_minute` (default 30, range 1..500). Nieuwe kaart in Site instellingen → Engineering met number-input. Rolling 60s window per admin-email, response bevat `remaining` en `limit`",
                "🧪 Curl-verificatie: limit=3 → 3× 200 → 4× 429",
            ],
        },
        {
            "version": "0.6.6-Beta",
            "date": "2026-02-09",
            "type": "feature",
            "highlights": [
                "🧱 **AdminDashboard modulair refactored** — het monolithische bestand van 3160 regels is opgesplitst in 13 zelfstandige componenten onder `/app/frontend/src/components/admin/`. `AdminDashboard.jsx` blijft nu ~85 regels (enkel router + layout)",
                "✨ **AI Vertaal-Assist knop** — nieuwe `AiTranslateButton` (violet chip met Sparkles-icoon) naast Portfolio-formulier (title + description) en Feedback notities-modal. Backend endpoint `POST /api/admin/ai/translate` gebruikt Claude Sonnet 4.6 via Emergent LLM Key",
                "🌐 **CMS EN-Sprint deel 2** — Cybersecurity + AdminMessageThread (Ticket Threads) UI-labels zijn nu volledig tweetalig. **Kritiek**: origineel klantbericht en reply-bodies worden NOOIT vertaald, alleen UI-labels",
            ],
        },
        {
            "version": "0.6.5-Beta",
            "date": "2026-02-12",
            "type": "feature",
            "highlights": [
                "🚧 Nieuwe **Onderhoudsmodus** (Maintenance / Coming-soon) — te schakelen via CMS → Site instellingen → Engineering tab. Speelse coming-soon-pagina met wobbly wrench-mascotte, NL/EN titel + bericht, optionele achtergrondafbeelding, nieuwsbrief-aanmelding (Brevo-ready) en versienummer",
                "MaintenanceGate polt elke 60s /api/site/maintenance — zodra je 'AAN' zet is de publieke site direct geblokkeerd. Admins (/admin/*) blijven altijd bereikbaar, plus ?preview=1 als bypass voor stafleden",
                "Publiek /api/site/version endpoint — footer + CMS sidebar tonen nu **automatisch** de actuele versie (was hard-coded)",
                "Formulier-refactor: adres en postcode zijn **niet meer verplicht** op portal-aanmelding, portal profiel én in de CMS gebruikersedit",
                "Land / Regio / Plaats worden nu **als platte tekst** getoond (mét landvlag-emoji) in plaats van als invoervelden — vullen ze automatisch via postcode-lookup",
                "AvatarPicker opgeschoond — **Overige** tab verwijderd. DiceBear v9 `top` filter forceert nu strikt korte kapsels voor mannelijke avatars (geen hijab of hoofddoek meer) en lange kapsels voor vrouwelijke avatars",
                "Versienummer bumped naar **v0.6.5-Beta** en APP_VERSION centraal beheerd in backend",
            ],
        },
        {
            "version": "0.5.5-Beta",
            "date": "2026-02-10",
            "type": "feature",
            "highlights": [
                "Password Reset UI-pagina op /admin/reset-password?token=… (backend en frontend werken volledig)",
                "Klantportaal aanvragen: adres, postcode, plaats, regio + land met 🇳🇱🇧🇪🇩🇪🇫🇷🇬🇧🇺🇸 emoji-vlaggen. Regio-lijst reageert op landkeuze (NL toont NL-provincies)",
                "Klantportaal welkomstblok: profielfoto (Avatar-component gedeeld tussen CMS en portaal) naast naam ingelogde klant",
                "Reviews marquee (Home) — 22s cyclus (2x sneller), 5x replicated array voor naadloos oneindig scrollen zonder lege plekken",
                "Floating review pill toont nu naam + bedrijf naast quote (was alleen quote)",
                "Assignee-labels tonen enkel voornaam+achternaam (fallback display_name of email local-part) — geen e-mail meer in dropdowns",
                "CMS mobile header: 'Terug naar site' knop ipv versietekst, geen logo (logo staat in hamburger-menu), compactere layout",
                "CMS mobile hamburger: klik buiten menu (backdrop) sluit het menu",
                "CMS zijmenu-logo: groter en gecentreerd bovenaan (h-12 lg:h-14)",
                "CMS badges: kleinere rode pillen (18px min-width) direct naast label voor compactere weergave",
                "Homepage hero mobile: kortere overline 'WEBSITES · IT · CYBERSECURITY' + text-4xl H1 past netjes binnen phone-kaders",
                "Calculator: knoppen in 1 horizontale rij met scroll ipv wrap, kortere labels op mobile ('Leeg', 'Deel', 'Offerte + wensen')",
                "Backend: UserDetailsUpdate + user_details endpoint uitgebreid met region + phone",
                "Backend: PortalRegistrationCreate + PortalRegistration uitgebreid met address/postal_code/city/region/country",
                "Avatar-component naar /app/frontend/src/components/Avatar.jsx verplaatst voor herbruik",
            ],
        },
        {
            "version": "0.5.4-Beta",
            "date": "2026-02-10",
            "type": "fix",
            "highlights": [
                "Theme-aware styling voor ALLE selects, inputs en textareas — geen witte-op-witte vakjes meer in CMS (thema-adaptief bg + border + option kleuren)",
                "CMS mobiel: nieuwe hamburger header met PearBlue-logo + versie-badge, zijmenu klapt uit/in",
                "CMS zijmenu: PearBlue logo bovenaan + profielfoto naast naam ingelogde gebruiker + taal (NL/EN) en thema-toggle onderaan",
                "Homepage klantverhalen: 2x weergave opgelost — enkele oneindige marquee (32s ipv 60s, ~2x sneller) met drag-to-scroll + hover-pauze",
                "Homepage hero-titel: schaalt netjes op smalle telefoons (text-4xl base) — geen half-doorgesneden titels meer",
                "Calculator mobiel: compact 3-kolom-grid altijd zichtbaar zodat de lijst met keuzes leesbaar blijft; totalen samengevoegd in kleinere blokken",
                "Klantportaal facturen: View toont PDF-preview modal in-page · PDF opent in nieuw tabblad via blob-URL · Print triggert direct printerscherm (fallback via hidden iframe voor popup-blockers)",
                "Klantportaal admin-shortcut + Uitloggen knop: geen overloop meer op smalle schermen (flex-wrap)",
                "Cybersecurity CMS: sticky rechterkolom heeft nu themakleur (surface) ipv transparant — geen overlap met tabelcellen op tablet",
                "Services page: 'vanaf €5 p/machine p/maand' vertaalt nu correct naar 'from €5 /machine /month' in Engels",
                "Footer 'Klantportaal' vertaalt naar 'Client portal' in Engels",
            ],
        },
        {
            "version": "0.5.3-Beta",
            "date": "2026-02-08",
            "type": "feature",
            "highlights": [
                "Nieuwe rol 'CRM' (Customer Relationship Manager) — mag klantgegevens bewerken + reset-mails sturen",
                "Uitgebreide gebruiker-bewerken modal in CMS (voornaam, achternaam, adres, postcode, plaats, land, bedrijf, KVK, BTW)",
                "Random pear+robot profielfoto generator (DiceBear bottts + PearBlue palet)",
                "Direct wachtwoord wijzigen door super_admin/beheerder + notificatie-mail naar klant",
                "Wachtwoord reset via publieke `/auth/reset-password/verify` + `/auth/reset-password/apply` endpoints",
                "Assignee-picker met voornaam + achternaam + rol + profielfoto voor Berichten, Feedback, Klantreviews en Portaal aanvragen",
                "Automatische lock op berichten/feedback zodra status 'afgerond' — behalve super_admin/admin",
                "Homepage: nieuwe reviews vervagen 1-voor-1 in/uit als drijvende pil bovenaan de hero",
                "Homepage: middelste reviews-sectie automatisch oneindig scrollend (marquee) met hover-pauze",
                "Calculator: 'Anders' vrij-tekstveld met info-tooltip (uitleg over flexibele prijs)",
                "Calculator: 'Contact' knop verwijderd — voer alles via het offerte-formulier",
                "Cybersecurity: 'Virusscanner openen' knop met unread-badge (verdwijnt na openen)",
                "Taal + thema-voorkeuren persistent in cookies + localStorage + user profile (`/auth/me/prefs`)",
                "Parallax logo: fullscreen watermark op alle pagina's + secondaire textuurlaag",
            ],
        },
        {
            "version": "0.5.2-Beta",
            "date": "2026-02-08",
            "type": "feature",
            "highlights": [
                "Nieuwe rol 'Financiën' toegevoegd — volledige financiële toegang",
                "AI Dashboard uitgebreid met Financiën-sectie (Emergent AI-kosten + Zoho Books, MOCKED)",
                "Filters 7d / 30d / 90d / 6m / 1-5j / custom in Financiën-dashboard",
                "Chat-rating (1-5 smileys) toegevoegd + analytics grafiek in AI Dashboard",
                "Fernet-encryptie voor Brevo API-key en IMAP-wachtwoorden in de database",
                "Calculator: per-categorie subtotalen (Eenmalig/Maandelijks/Uurlijks)",
                "Calculator: 'Offerte aanvragen en calculatie en wensen mee verzenden' knop met dedicated formulier",
                "Nieuwe 'SFEER EN VERHAAL VAN UW WEBSITE' textarea in offerte-flow",
                "Wishlist + totalen worden meegestuurd in de offerte-mail",
                "Mobiele share-tekst: 'Dit is mijn wishlist bij PearBlue voor mijn droom website, IT platform en de beveiliging'",
                "Mailbox-duplicaat-check om dubbele IMAP-sync te voorkomen",
            ],
        },
        {
            "version": "0.5.1-Beta",
            "date": "2026-02-08",
            "type": "minor",
            "highlights": [
                "Parallax pear-achtergrond zichtbaarder (5,5% opacity + 4,5% accent)",
                "Homepage-scroller: 'Transparant' toegevoegd tussen de kernwaarden",
                "About: extra paragraaf over transparantie in uren/projecten/prijzen",
                "Diensten: Cybersecurity prijs €5 p/machine → €5 p/machine p/maand",
                "Newsletter footer-tekst ingekort (geen frequentie-belofte meer)",
                "Calculator: onderste doublet 'Setup/Per maand/Uurlijks €0' verwijderd",
                "Offerte-knop hernoemd + calculator-inhoud gaat mee in het offerte-verzoek",
                "Sfeer & Verhaal veld toegevoegd aan Contact/Offerte-formulier",
                "Ratings 1-5 met emoji op chat + support-tickets",
                "Nieuwe rol 'Financien' voor toegang tot AI Dashboard financials",
                "AI Dashboard uitgebreid met (MOCKED) Zoho Books financials + Emergent build-cost trackers",
            ],
        },
        {
            "version": "0.5.0-Beta",
            "date": "2026-02-08",
            "type": "feature",
            "highlights": [
                "Nieuwe CMS-tabs: Mailboxen (IMAP) + Mailmarketing (Brevo) + Virusscanner — alle MOCKED",
                "Priority-balloons Major/P1/P2 boven changelog-balloon",
                "User-details endpoints (adres/KVK/BTW/wachtwoord-reset)",
                "Avatar + prettyRole in Feedback/Messages/Cybersecurity",
                "Sticky action-kolom in Cybersecurity table",
                "Nieuwsbrief-aanmelding in footer + analytics chart in CMS",
            ],
        },
        {
            "version": "0.4.0-Beta",
            "date": "2026-02-08",
            "type": "feature",
            "highlights": [
                "3-tab prijslijst (Website / ICT / Cybersecurity) met combined calculator",
                "Kostencalculator: subtotaal + BTW 21% + totaal + Wishlist + Delen",
                "Full-viewport parallax pear-achtergrond",
                "Kruisrol-toewijzing op Feedback + Messages",
                "Portfolio-import van 6 curated cases + archive-functie",
                "Messages: sub-tabs Postvak IN / Spam / Archief, prioriteit P1-P4/Major, bulk-delete",
                "Cybersecurity: OS/browser/device/land verrijking + captcha-verified chart",
                "Changelog-pagina + CMS version-bar",
            ],
        },
        {
            "version": "0.3.0-Beta",
            "date": "2026-02-08",
            "type": "feature",
            "highlights": [
                "Volledige `/prijslijst` (Excel-bron) + calculator met smart average",
                "LocalCaptcha + akkoord-tekst op contact/portal/reviews/chatbot",
                "IP-rate-limits + block-logging in Cybersecurity CMS",
                "Feedback-widget + Feedback CMS met status/toewijzing",
                "Mobiele header (thema/taal in hamburger)",
                "Privacy pagina + Google Maps (Delfzijl)",
                "Terms Artikel 5.4 '5 revisierondes'",
            ],
        },
        {
            "version": "0.2.0-Beta",
            "date": "2026-02-08",
            "type": "feature",
            "highlights": [
                "AI Chat anti-spam + agent-handoff",
                "Ticket-bijlagen (client → Zoho Desk multipart)",
                "Trustpilot script bugfix (SSR-injectie)",
                "Gebruikersbeheer CMS met 6 rollen",
                "Custom scripts CMS (header/footer)",
                "Algemene voorwaarden pagina",
                "Portal ticket detail met replies",
            ],
        },
        {
            "version": "0.1.0-Beta",
            "date": "2026-02-07",
            "type": "major",
            "highlights": [
                "Stripe iDEAL Betaal Nu op Zoho-facturen",
                "Review invitations + Trust-stats UI",
                "Portal Zoho project-detail (in-app) + i18n",
                "Zoho OAuth portaal (Books / Projects / Desk)",
                "Klantreviews met CMS-moderatie",
                "Cookie-banner + GA4 opt-in",
                "AI Dashboard (Claude 4.6 chatbot analytics)",
                "5-pagina site (Home/Over ons/Diensten/Portfolio/Contact)",
                "NL/EN i18n + donker/licht thema",
                "Contact-formulier + admin CMS (portfolio, messages, settings)",
            ],
        },
    ]
    return {"current": entries[0]["version"], "entries": entries}


# ---- Portfolio: archive support ----
@api_router.patch("/projects/{project_id}")
async def patch_project(project_id: str, patch: dict, current=Depends(require_admin)):
    allowed = {"title", "category", "tag", "description", "title_en", "description_en", "image_url", "external_url", "archived"}
    upd = {k: v for k, v in (patch or {}).items() if k in allowed}
    if not upd:
        raise HTTPException(400, "Nothing to update")
    upd["updated_at"] = datetime.now(timezone.utc).isoformat()
    res = await db.projects.update_one({"id": project_id}, {"$set": upd})
    if res.matched_count == 0:
        raise HTTPException(404, "Project not found")
    return {"status": "updated"}


# ---- Priority alerts (Major / P1 / P2) — CMS balloons ----
@api_router.get("/admin/priority-alerts")
async def priority_alerts(current=Depends(require_admin)):
    """Aggregate open Major/P1/P2 items across contact_messages so the CMS can show alert balloons."""
    open_statuses = {"$nin": ["done", "archived"]}
    counts = {"Major": 0, "P1": 0, "P2": 0}
    latest_by_prio: dict[str, dict] = {}
    async for doc in db.contact_messages.find(
        {"priority": {"$in": ["Major", "P1", "P2"]}, "status": open_statuses, "spam": {"$ne": True}},
        {"_id": 0, "id": 1, "priority": 1, "name": 1, "subject": 1, "created_at": 1},
    ).sort("created_at", -1):
        p = doc.get("priority") or "P3"
        if p not in counts:
            continue
        counts[p] += 1
        if p not in latest_by_prio:
            latest_by_prio[p] = doc
    return {"counts": counts, "latest": latest_by_prio}


# ---- Newsletter signup (public, no captcha per user request) ----
class NewsletterSignup(BaseModel):
    email: str = Field(..., min_length=3, max_length=200)
    language: Optional[str] = "nl"
    source: Optional[str] = "footer"


@api_router.post("/newsletter/subscribe")
async def newsletter_subscribe(payload: NewsletterSignup, request: Request):
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(400, "Ongeldig e-mailadres")
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "unknown").split(",")[0].strip()
    # Idempotent: silently upsert
    doc = {
        "email": email,
        "language": payload.language or "nl",
        "source": payload.source or "footer",
        "ip": ip,
        "user_agent": request.headers.get("user-agent", "")[:200],
        "subscribed_at": datetime.now(timezone.utc).isoformat(),
        "active": True,
    }
    await db.newsletter_subscribers.update_one({"email": email}, {"$set": doc}, upsert=True)
    # NOTE: MOCKED — a real integration would push this to Brevo via their API using the key stored in
    # site_settings.brevo_api_key. See /api/admin/brevo/* endpoints for the connection UI.
    return {"status": "subscribed"}


@api_router.get("/admin/newsletter/stats")
async def newsletter_stats(current=Depends(require_admin)):
    total = await db.newsletter_subscribers.count_documents({"active": True})
    since = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    docs = await db.newsletter_subscribers.find(
        {"active": True, "subscribed_at": {"$gte": since}},
        {"_id": 0, "subscribed_at": 1, "source": 1},
    ).to_list(20000)
    by_day: dict[str, int] = {}
    by_source: dict[str, int] = {}
    for d in docs:
        try:
            k = d["subscribed_at"][:10]
        except Exception:
            continue
        by_day[k] = by_day.get(k, 0) + 1
        s = d.get("source", "footer")
        by_source[s] = by_source.get(s, 0) + 1
    return {
        "total": total,
        "last_30d": len(docs),
        "daily": [{"day": k, "count": v} for k, v in sorted(by_day.items())],
        "sources": [{"source": k, "count": v} for k, v in sorted(by_source.items(), key=lambda x: -x[1])],
    }


@api_router.get("/admin/newsletter/subscribers")
async def newsletter_subscribers(current=Depends(require_admin)):
    docs = await db.newsletter_subscribers.find({}, {"_id": 0}).sort("subscribed_at", -1).to_list(500)
    return docs


# ---- Brevo integration (settings + stub) ----
class BrevoSettings(BaseModel):
    api_key: Optional[str] = None
    from_email: Optional[str] = "communication-noreply@pearblue.nl"
    from_name: Optional[str] = "PearBlue"
    enabled: Optional[bool] = False


@api_router.get("/admin/brevo/settings")
async def brevo_settings(current=Depends(require_admin)):
    doc = await db.integrations.find_one({"key": "brevo"}, {"_id": 0}) or {}
    # Never send the raw API key back — only whether it's set.
    return {
        "from_email": doc.get("from_email", "communication-noreply@pearblue.nl"),
        "from_name": doc.get("from_name", "PearBlue"),
        "enabled": bool(doc.get("enabled")),
        "api_key_set": bool(doc.get("api_key")),
    }


@api_router.put("/admin/brevo/settings")
async def save_brevo_settings(payload: BrevoSettings, current=Depends(require_admin)):
    upd = {"key": "brevo", "updated_at": datetime.now(timezone.utc).isoformat(), "updated_by": current.get("email")}
    if payload.api_key: upd["api_key"] = enc_secret(payload.api_key.strip())
    if payload.from_email: upd["from_email"] = payload.from_email.strip()
    if payload.from_name: upd["from_name"] = payload.from_name.strip()
    if payload.enabled is not None: upd["enabled"] = bool(payload.enabled)
    await db.integrations.update_one({"key": "brevo"}, {"$set": upd}, upsert=True)
    return {"status": "saved", "encrypted": _secret_cipher is not None}


@api_router.get("/admin/brevo/campaigns")
async def brevo_campaigns(current=Depends(require_admin)):
    """MOCKED — returns a placeholder response. Real Brevo API integration to be wired
    against https://api.brevo.com/v3/emailCampaigns once the api_key is set."""
    doc = await db.integrations.find_one({"key": "brevo"}, {"_id": 0}) or {}
    if not doc.get("api_key"):
        return {"mocked": True, "reason": "no_api_key", "campaigns": []}
    return {
        "mocked": True,
        "reason": "endpoint_not_wired",
        "campaigns": [
            {"id": "demo-1", "name": "Welkomstmail (demo)", "status": "sent", "sent": 148, "opened": 92, "clicked": 41},
            {"id": "demo-2", "name": "Nieuwsbrief Q1 (demo)", "status": "draft", "sent": 0, "opened": 0, "clicked": 0},
        ],
    }


# ---- IMAP Mailboxes (stub — settings only, no real fetching yet) ----
class MailboxCreate(BaseModel):
    label: str = Field(..., min_length=1, max_length=80)
    email: str = Field(..., min_length=3, max_length=200)
    host: str = Field(..., min_length=1, max_length=200)
    port: int = Field(993, ge=1, le=65535)
    username: str = Field(..., min_length=1, max_length=200)
    password: str = Field(..., min_length=1, max_length=200)
    use_ssl: bool = True
    folder: str = Field("INBOX", min_length=1, max_length=80)
    # RBAC: which roles may see the messages ingested from this mailbox in the
    # CMS Berichten tab. Empty = everyone with `messages` permission (default).
    # super_admin always sees everything regardless of this list.
    allowed_roles: List[str] = Field(default_factory=list)


class MailboxUpdate(BaseModel):
    label: Optional[str] = Field(None, min_length=1, max_length=80)
    email: Optional[str] = Field(None, min_length=3, max_length=200)
    host: Optional[str] = Field(None, min_length=1, max_length=200)
    port: Optional[int] = Field(None, ge=1, le=65535)
    username: Optional[str] = Field(None, min_length=1, max_length=200)
    password: Optional[str] = Field(None, min_length=1, max_length=200)
    use_ssl: Optional[bool] = None
    folder: Optional[str] = Field(None, min_length=1, max_length=80)
    backfill_days: Optional[int] = Field(None, ge=1, le=365)
    allowed_roles: Optional[List[str]] = None


@api_router.get("/admin/mailboxes")
async def list_mailboxes(current=Depends(require_admin)):
    docs = await db.mailboxes.find({}, {"_id": 0, "password": 0}).to_list(50)
    return docs


@api_router.post("/admin/mailboxes")
async def add_mailbox(payload: MailboxCreate, current=Depends(require_admin)):
    # Only super_admin + beheerder can add mailboxes
    if current.get("role") not in {"super_admin", "admin", "beheerder"}:
        raise HTTPException(403, "Alleen beheerders en super admins mogen mailboxen toevoegen")
    email_norm = payload.email.strip().lower()
    # Prevent duplicate mailboxes to avoid double IMAP sync of the same account
    existing = await db.mailboxes.find_one({"email": email_norm})
    if existing:
        raise HTTPException(409, f"Mailbox met e-mail {email_norm} bestaat al — dubbele sync voorkomen.")
    doc = {
        "id": str(uuid.uuid4()),
        "label": payload.label.strip(),
        "email": email_norm,
        "host": payload.host.strip(),
        "port": payload.port,
        "username": payload.username.strip(),
        "password": enc_secret(payload.password),  # Fernet-encrypted at rest
        "use_ssl": payload.use_ssl,
        "folder": (payload.folder or "INBOX").strip() or "INBOX",
        "backfill_days": 30,
        "allowed_roles": [r.strip() for r in (payload.allowed_roles or []) if r and r.strip()],
        "last_uid": None,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "created_by": current.get("email"),
        "last_sync": None,
    }
    await db.mailboxes.insert_one(doc)
    doc.pop("password", None)
    doc.pop("_id", None)
    return doc


@api_router.patch("/admin/mailboxes/{mid}")
async def update_mailbox(mid: str, payload: MailboxUpdate, current=Depends(require_admin)):
    """Update mailbox settings (host/port/credentials/folder/backfill). Password
    is optional — passing an empty string leaves the existing password intact."""
    if current.get("role") not in {"super_admin", "admin", "beheerder"}:
        raise HTTPException(403, "Alleen beheerders en super admins mogen mailboxen wijzigen")
    existing = await db.mailboxes.find_one({"id": mid})
    if not existing:
        raise HTTPException(404, "Mailbox niet gevonden")
    update: dict = {}
    if payload.label is not None: update["label"] = payload.label.strip()
    if payload.email is not None:
        new_email = payload.email.strip().lower()
        if new_email != existing.get("email"):
            dup = await db.mailboxes.find_one({"email": new_email, "id": {"$ne": mid}})
            if dup:
                raise HTTPException(409, f"Mailbox met e-mail {new_email} bestaat al")
        update["email"] = new_email
    if payload.host is not None: update["host"] = payload.host.strip()
    if payload.port is not None: update["port"] = payload.port
    if payload.username is not None: update["username"] = payload.username.strip()
    if payload.password:  # empty string / None → keep existing
        update["password"] = enc_secret(payload.password)
    if payload.use_ssl is not None: update["use_ssl"] = payload.use_ssl
    if payload.folder is not None: update["folder"] = payload.folder.strip() or "INBOX"
    if payload.backfill_days is not None: update["backfill_days"] = payload.backfill_days
    if payload.allowed_roles is not None:
        update["allowed_roles"] = [r.strip() for r in payload.allowed_roles if r and r.strip()]
    if not update:
        return {"status": "noop"}
    update["updated_at"] = datetime.now(timezone.utc).isoformat()
    update["updated_by"] = current.get("email")
    await db.mailboxes.update_one({"id": mid}, {"$set": update})
    doc = await db.mailboxes.find_one({"id": mid}, {"_id": 0, "password": 0})
    return doc


@api_router.post("/admin/mailboxes/{mid}/reset-uid")
async def reset_mailbox_uid(mid: str, current=Depends(require_admin)):
    """Clear `last_uid` on a mailbox so the next sync backfills from scratch.
    Useful when you want to re-import already-read INBOX content after
    changing the backfill window or migrating from an earlier parser version."""
    if current.get("role") not in {"super_admin", "admin", "beheerder"}:
        raise HTTPException(403, "Alleen beheerders en super admins mogen dit doen")
    res = await db.mailboxes.update_one({"id": mid}, {"$set": {"last_uid": None}})
    if res.matched_count == 0:
        raise HTTPException(404, "Mailbox niet gevonden")
    return {"status": "reset", "last_uid": None}


@api_router.delete("/admin/mailboxes/{mid}")
async def del_mailbox(mid: str, current=Depends(require_admin)):
    if current.get("role") not in {"super_admin", "admin", "beheerder"}:
        raise HTTPException(403, "Alleen beheerders en super admins mogen mailboxen verwijderen")
    res = await db.mailboxes.delete_one({"id": mid})
    if res.deleted_count == 0:
        raise HTTPException(404, "Mailbox niet gevonden")
    return {"status": "deleted"}


@api_router.post("/admin/mailboxes/sync-now")
async def mailboxes_sync_now(current=Depends(require_admin)):
    """Force an immediate IMAP scan across every configured mailbox.
    Used from the CMS 'Sync nu' button next to the mailboxes list."""
    totals = await imap_sync_all(db, dec_secret)
    await _log_activity(current.get("email"), "imap_sync_manual", meta=totals)
    return totals


@api_router.get("/admin/mailboxes/ingested")
async def mailboxes_ingested(current=Depends(require_admin)):
    """Recent IMAP ingest log so admins can see what was picked up."""
    items = await db.imap_ingested.find({}, {"_id": 0}).sort("ingested_at", -1).to_list(100)
    return items


@api_router.post("/admin/mailboxes/rebuild-matches")
async def mailboxes_rebuild_matches(current=Depends(require_admin)):
    """Re-classify every existing imap_ingested row without a ticket_ref, and
    update `matched_kind`/`matched_id`/`ticket_ref` for the ones we can now
    match to an existing contact_message / review / registration. External
    customer emails (from senders outside PearBlue's own notification domains)
    that still have no match get a fresh contact_message auto-created."""
    from imap_parser import _classify_notification, _is_own_notification_sender, _create_ticket_from_email  # local import
    checked = 0
    matched = 0
    auto_created = 0
    # Idempotent filter — only touch rows that have NEITHER a ticket_ref NOR a
    # matched_kind. A previous successful match leaves matched_kind set, so
    # re-running the endpoint won't re-count those rows.
    cursor = db.imap_ingested.find({
        "$and": [
            {"$or": [{"ticket_ref": None}, {"ticket_ref": {"$exists": False}}]},
            {"$or": [{"matched_kind": None}, {"matched_kind": {"$exists": False}}]},
        ]
    })
    async for r in cursor:
        checked += 1
        subject = r.get("subject") or ""
        from_email = r.get("from_email") or ""
        kind, name, coll = _classify_notification(subject)
        if kind and coll and name:
            try:
                pattern = {"$regex": f"^{_re.escape(name)}$", "$options": "i"}
                match = await db[coll].find_one({"name": pattern}, sort=[("created_at", -1)])
            except Exception:
                match = None
            if match:
                upd = {
                    "matched_kind": kind,
                    "matched_collection": coll,
                    "matched_id": match.get("id"),
                    "matched_display": match.get("name") or match.get("email"),
                }
                if kind in {"contact", "chat_handoff"} and match.get("ticket_ref"):
                    upd["ticket_ref"] = match["ticket_ref"]
                await db.imap_ingested.update_one({"_id": r["_id"]}, {"$set": upd})
                matched += 1
                continue
        # No notification match — is this an external customer email? Auto-create
        # a contact_message so it lands in the Berichten tab.
        if from_email and not _is_own_notification_sender(from_email, subject):
            # Build a synthetic {subject, from_email, from_name, body} dict
            # matching what _create_ticket_from_email expects.
            m_dict = {
                "uid": r.get("uid"),
                "message_id": r.get("message_id"),
                "subject": subject,
                "from_email": from_email,
                "from_name": r.get("from_name") or "",
                "body": r.get("body") or "",
            }
            mbox_dict = {"id": r.get("mailbox_id")}
            new_msg = await _create_ticket_from_email(db, m_dict, mbox_dict)
            if new_msg:
                await db.imap_ingested.update_one({"_id": r["_id"]}, {"$set": {
                    "matched_kind": "contact_auto",
                    "matched_collection": "contact_messages",
                    "matched_id": new_msg["id"],
                    "matched_display": new_msg.get("name") or new_msg.get("email"),
                    "ticket_ref": new_msg.get("ticket_ref"),
                }})
                matched += 1
                auto_created += 1
    await _log_activity(current.get("email"), "imap_rebuild_matches", meta={"checked": checked, "matched": matched, "auto_created": auto_created})
    return {"checked": checked, "matched": matched, "auto_created": auto_created}


# ---- Virus scanner (stub — records only, no real scanning) ----
@api_router.get("/admin/virus-scanner/logs")
async def virus_logs(current=Depends(require_permission("cybersecurity"))):
    docs = await db.virus_scans.find({}, {"_id": 0}).sort("detected_at", -1).to_list(300)
    return docs


@api_router.post("/admin/virus-scanner/{scan_id}/quarantine")
async def virus_quarantine(scan_id: str, current=Depends(require_permission("cybersecurity"))):
    res = await db.virus_scans.update_one({"id": scan_id}, {"$set": {"quarantined": True, "quarantined_at": datetime.now(timezone.utc).isoformat()}})
    if res.matched_count == 0:
        raise HTTPException(404, "Niet gevonden")
    return {"status": "quarantined"}


@api_router.post("/admin/virus-scanner/{scan_id}/restore")
async def virus_restore(scan_id: str, current=Depends(require_permission("cybersecurity"))):
    res = await db.virus_scans.update_one({"id": scan_id}, {"$set": {"quarantined": False, "restored_at": datetime.now(timezone.utc).isoformat()}})
    if res.matched_count == 0:
        raise HTTPException(404, "Niet gevonden")
    return {"status": "restored"}


# ---- Extended user details (address / KVK / password reset) ----
class UserDetailsUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    address: Optional[str] = None
    postal_code: Optional[str] = None
    house_number: Optional[str] = None
    city: Optional[str] = None
    region: Optional[str] = None
    country: Optional[str] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    kvk: Optional[str] = None
    tax_id: Optional[str] = None
    profile_picture: Optional[str] = None


@api_router.get("/admin/users/{email}/details")
async def user_details(email: str, current=Depends(require_permission("users"))):
    doc = await db.admins.find_one({"email": email.lower().strip()}, {"_id": 0, "password_hash": 0}) or {}
    return {
        "email": doc.get("email"),
        "role": doc.get("role"),
        "first_name": doc.get("first_name") or "",
        "last_name": doc.get("last_name") or "",
        "address": doc.get("address") or "",
        "postal_code": doc.get("postal_code") or "",
        "house_number": doc.get("house_number") or "",
        "city": doc.get("city") or "",
        "region": doc.get("region") or "",
        "country": doc.get("country") or "Nederland",
        "phone": doc.get("phone") or "",
        "company": doc.get("company") or "",
        "kvk": doc.get("kvk") or "",
        "tax_id": doc.get("tax_id") or "",
        "profile_picture": doc.get("profile_picture") or "",
    }


@api_router.put("/admin/users/{email}/details")
async def update_user_details(email: str, payload: UserDetailsUpdate, current=Depends(require_permission("users"))):
    # Only super_admin / admin / beheerder / CRM can edit user profile details
    if current.get("role") not in {"super_admin", "admin", "beheerder", "crm"}:
        raise HTTPException(403, "Onvoldoende rechten")
    email_l = email.lower().strip()
    upd = {k: v for k, v in payload.model_dump(exclude_none=True).items()}
    upd["updated_at"] = datetime.now(timezone.utc).isoformat()
    upd["updated_by"] = current.get("email")
    await db.admins.update_one({"email": email_l}, {"$set": upd}, upsert=False)
    # NOTE: MOCKED — a full implementation should also push to Zoho Books
    # via zoho_portal.update_contact(email, first_name=..., last_name=..., etc.)
    return {"status": "updated", "zoho_synced": False, "note": "Zoho 2-way sync is MOCKED — see roadmap"}


@api_router.post("/admin/users/{email}/reset-password")
async def send_password_reset(email: str, current=Depends(require_admin)):
    # CRM + super_admin + beheerder + admin can send reset emails
    if current.get("role") not in {"super_admin", "admin", "beheerder", "crm"}:
        raise HTTPException(403, "Onvoldoende rechten")
    email_l = email.lower().strip()
    doc = await db.admins.find_one({"email": email_l}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Gebruiker niet gevonden")
    # Generate a signed reset token (short-lived)
    token = jwt.encode(
        {"sub": email_l, "exp": datetime.now(timezone.utc) + timedelta(hours=1), "purpose": "reset"},
        os.environ.get("JWT_SECRET", "dev-secret"),
        algorithm="HS256",
    )
    frontend = os.environ.get("FRONTEND_URL", "https://pearblue.nl")
    reset_url = f"{frontend}/admin/reset-password?token={token}"
    try:
        await _send_email(
            to=[email_l],
            subject="Reset je PearBlue wachtwoord",
            html=f"<p>Klik hier om je wachtwoord opnieuw in te stellen (verloopt binnen 1 uur):</p><p><a href=\"{reset_url}\">{reset_url}</a></p>",
        )
    except Exception as e:
        logger.warning(f"Reset mail failed: {e}")
    return {"status": "sent", "email": email_l, "expires_in_minutes": 60}


# ---- Public: verify + apply a password reset token ----
class PasswordResetApply(BaseModel):
    token: str
    new_password: str = Field(..., min_length=8, max_length=200)


@api_router.get("/auth/reset-password/verify")
async def verify_reset_token(token: str):
    try:
        payload = jwt.decode(token, os.environ.get("JWT_SECRET", "dev-secret"), algorithms=["HS256"])
        if payload.get("purpose") != "reset":
            raise HTTPException(400, "Ongeldig token")
        return {"valid": True, "email": payload.get("sub")}
    except jwt.ExpiredSignatureError:
        raise HTTPException(400, "Token verlopen")
    except jwt.InvalidTokenError:
        raise HTTPException(400, "Ongeldig token")


@api_router.post("/auth/reset-password/apply")
async def apply_reset_token(payload: PasswordResetApply):
    try:
        decoded = jwt.decode(payload.token, os.environ.get("JWT_SECRET", "dev-secret"), algorithms=["HS256"])
        if decoded.get("purpose") != "reset":
            raise HTTPException(400, "Ongeldig token")
        email_l = decoded.get("sub")
    except jwt.ExpiredSignatureError:
        raise HTTPException(400, "Token verlopen")
    except jwt.InvalidTokenError:
        raise HTTPException(400, "Ongeldig token")
    new_hash = bcrypt.hashpw(payload.new_password.encode(), bcrypt.gensalt()).decode()
    res = await db.admins.update_one({"email": email_l}, {"$set": {"password_hash": new_hash, "password_updated_at": datetime.now(timezone.utc).isoformat()}})
    if res.matched_count == 0:
        raise HTTPException(404, "Gebruiker niet gevonden")
    return {"status": "updated", "email": email_l}


# ---- Admin: directly change a user's password (super_admin + beheerder only) ----
class AdminChangePassword(BaseModel):
    new_password: str = Field(..., min_length=8, max_length=200)
    send_notification: bool = True


@api_router.post("/admin/users/{email}/change-password")
async def admin_change_password(email: str, payload: AdminChangePassword, current=Depends(require_admin)):
    if current.get("role") not in {"super_admin", "admin", "beheerder"}:
        raise HTTPException(403, "Alleen super_admin of beheerder mag wachtwoorden direct wijzigen")
    email_l = email.lower().strip()
    doc = await db.admins.find_one({"email": email_l})
    if not doc:
        raise HTTPException(404, "Gebruiker niet gevonden")
    new_hash = bcrypt.hashpw(payload.new_password.encode(), bcrypt.gensalt()).decode()
    await db.admins.update_one(
        {"email": email_l},
        {"$set": {"password_hash": new_hash, "password_updated_at": datetime.now(timezone.utc).isoformat(), "password_changed_by": current.get("email")}},
    )
    if payload.send_notification and RESEND_API_KEY:
        try:
            await _send_email(
                to=[email_l],
                subject="Je PearBlue wachtwoord is gewijzigd",
                html=(
                    f"<p>Beste,</p>"
                    f"<p>Je PearBlue wachtwoord is zojuist gewijzigd door {current.get('email')}. "
                    f"Log opnieuw in met je nieuwe wachtwoord.</p>"
                    f"<p>Herken je deze actie niet? Neem direct contact op via <a href=\"mailto:info@pearblue.nl\">info@pearblue.nl</a>.</p>"
                ),
            )
        except Exception as e:
            logger.warning(f"Password change notify failed: {e}")
    return {"status": "updated", "email": email_l, "notified": bool(payload.send_notification and RESEND_API_KEY)}


# ---- User self-preferences (lang + theme) ----
class UserPrefs(BaseModel):
    lang: Optional[str] = Field(None, pattern="^(nl|en)$")
    theme_mode: Optional[str] = Field(None, pattern="^(light|dark|system)$")


@api_router.patch("/auth/me/prefs")
async def update_my_prefs(payload: UserPrefs, current=Depends(require_admin)):
    email_l = (current.get("email") or "").lower().strip()
    if not email_l:
        raise HTTPException(400, "Geen e-mail in token")
    upd = {}
    if payload.lang: upd["pref_lang"] = payload.lang
    if payload.theme_mode: upd["pref_theme"] = payload.theme_mode
    if not upd:
        return {"status": "noop"}
    upd["prefs_updated_at"] = datetime.now(timezone.utc).isoformat()
    await db.admins.update_one({"email": email_l}, {"$set": upd}, upsert=False)
    return {"status": "saved", **upd}


@api_router.get("/auth/me/prefs")
async def get_my_prefs(current=Depends(require_admin)):
    email_l = (current.get("email") or "").lower().strip()
    doc = await db.admins.find_one({"email": email_l}, {"_id": 0, "pref_lang": 1, "pref_theme": 1}) or {}
    return {"lang": doc.get("pref_lang"), "theme_mode": doc.get("pref_theme")}


# ---- Notify user by email after their profile/details change ----
@api_router.post("/admin/users/{email}/notify-updated")
async def notify_user_updated(email: str, current=Depends(require_admin)):
    if current.get("role") not in {"super_admin", "admin", "beheerder", "crm"}:
        raise HTTPException(403, "Onvoldoende rechten")
    email_l = email.lower().strip()
    doc = await db.admins.find_one({"email": email_l})
    if not doc:
        raise HTTPException(404, "Gebruiker niet gevonden")
    if RESEND_API_KEY:
        try:
            await _send_email(
                to=[email_l],
                subject="Je PearBlue accountgegevens zijn bijgewerkt",
                html=(
                    "<p>Beste,</p>"
                    "<p>Je accountgegevens (naam, adres of bedrijfsinformatie) zijn zojuist bijgewerkt door PearBlue. "
                    "Log in op je portaal om je bijgewerkte gegevens te bekijken.</p>"
                    "<p>Herken je deze wijziging niet? Neem contact op via <a href=\"mailto:info@pearblue.nl\">info@pearblue.nl</a>.</p>"
                ),
            )
        except Exception as e:
            logger.warning(f"Notify-updated mail failed: {e}")
    return {"status": "sent", "email": email_l}


# ---- Virus scanner: unread/quarantined counter for the sidebar badge ----
@api_router.get("/admin/virus-scanner/unread")
async def virus_unread(current=Depends(require_permission("cybersecurity"))):
    """Count of virus events not yet acknowledged (whether quarantined or not)."""
    count = await db.virus_scans.count_documents({"acknowledged": {"$ne": True}})
    return {"count": count}


@api_router.post("/admin/virus-scanner/acknowledge-all")
async def virus_ack_all(current=Depends(require_permission("cybersecurity"))):
    """Called when the user opens the virus scanner tab — clears the badge."""
    res = await db.virus_scans.update_many(
        {"acknowledged": {"$ne": True}},
        {"$set": {"acknowledged": True, "acknowledged_at": datetime.now(timezone.utc).isoformat(), "acknowledged_by": current.get("email")}},
    )
    return {"acknowledged": res.modified_count}



# ---------------------------------------------------------------------------
# Financials Dashboard (Emergent AI costs + Zoho Books stats)
# Access: super_admin, admin (legacy), beheerder, financien
# Everything is currently MOCKED / stubbed until Zoho Books credentials are wired.
# ---------------------------------------------------------------------------
def _range_from_period(period: str, custom_from: Optional[str], custom_to: Optional[str]):
    now = datetime.now(timezone.utc)
    end = now
    if period == "custom" and custom_from and custom_to:
        try:
            start = datetime.fromisoformat(custom_from).replace(tzinfo=timezone.utc)
            end = datetime.fromisoformat(custom_to).replace(tzinfo=timezone.utc)
        except Exception:
            raise HTTPException(400, "Ongeldige custom datumreeks (gebruik ISO-8601)")
    else:
        mapping = {
            "7d": 7, "30d": 30, "90d": 90,
            "6m": 183, "1y": 365, "2y": 730,
            "3y": 1095, "4y": 1460, "5y": 1825,
        }
        days = mapping.get(period, 30)
        start = now - timedelta(days=days)
    return start, end


# ============================================================================
# Zoho Books integration — admin-configurable via CMS (Site instellingen →
# Engineering → Zoho Books) instead of env vars. Credentials are encrypted at
# rest with Fernet (same cipher as Brevo/IMAP passwords). If any field is
# empty the /admin/financials endpoint falls back to mocked data so the CMS
# still renders.
# ============================================================================

class ZohoBooksCreds(BaseModel):
    client_id: Optional[str] = ""
    client_secret: Optional[str] = ""
    refresh_token: Optional[str] = ""
    org_id: Optional[str] = ""
    dc: Optional[str] = "eu"  # "eu" | "com" | "in" | "com.au"


class ZohoBooksCredsUpdate(BaseModel):
    client_id: Optional[str] = Field(None, max_length=200)
    client_secret: Optional[str] = Field(None, max_length=200)
    refresh_token: Optional[str] = Field(None, max_length=500)
    org_id: Optional[str] = Field(None, max_length=100)
    dc: Optional[str] = Field(None, pattern="^(eu|com|in|com\\.au)$")


def _books_endpoints(dc: str) -> tuple:
    """Return (accounts_url, api_base) for the given Zoho data-centre."""
    dc = (dc or "eu").lower()
    if dc == "eu":
        return "https://accounts.zoho.eu", "https://www.zohoapis.eu/books/v3"
    if dc == "in":
        return "https://accounts.zoho.in", "https://www.zohoapis.in/books/v3"
    if dc == "com.au":
        return "https://accounts.zoho.com.au", "https://www.zohoapis.com.au/books/v3"
    return "https://accounts.zoho.com", "https://www.zohoapis.com/books/v3"


async def _get_books_creds() -> Optional[dict]:
    """Fetch stored Zoho Books creds; decrypt secrets. Returns None if incomplete."""
    doc = await db.integrations.find_one({"_id": "zoho_books"}, {"_id": 0})
    if not doc:
        return None
    cid = dec_secret(doc.get("client_id", "")) or ""
    cs = dec_secret(doc.get("client_secret", "")) or ""
    rt = dec_secret(doc.get("refresh_token", "")) or ""
    org = (doc.get("org_id") or "").strip()
    dc = doc.get("dc") or "eu"
    if not (cid and cs and rt and org):
        return None
    return {"client_id": cid, "client_secret": cs, "refresh_token": rt, "org_id": org, "dc": dc}


@api_router.get("/admin/integrations/zoho-books")
async def get_zoho_books_status(current=Depends(require_admin)):
    doc = await db.integrations.find_one({"_id": "zoho_books"}, {"_id": 0}) or {}
    return {
        "configured": bool(doc.get("refresh_token") and doc.get("org_id")),
        "client_id_last4": (dec_secret(doc.get("client_id", ""))[-4:] if doc.get("client_id") else ""),
        "org_id": doc.get("org_id", ""),
        "dc": doc.get("dc", "eu"),
        "updated_at": doc.get("updated_at"),
    }


@api_router.put("/admin/integrations/zoho-books")
async def put_zoho_books_creds(payload: ZohoBooksCredsUpdate, current=Depends(require_admin)):
    if current.get("role") not in {"super_admin", "admin", "beheerder"}:
        raise HTTPException(403, "Alleen beheerders mogen integraties instellen")
    updates = {}
    if payload.client_id is not None:
        updates["client_id"] = enc_secret(payload.client_id.strip())
    if payload.client_secret is not None:
        updates["client_secret"] = enc_secret(payload.client_secret.strip())
    if payload.refresh_token is not None:
        updates["refresh_token"] = enc_secret(payload.refresh_token.strip())
    if payload.org_id is not None:
        updates["org_id"] = payload.org_id.strip()
    if payload.dc is not None:
        updates["dc"] = payload.dc.strip()
    updates["updated_at"] = datetime.now(timezone.utc).isoformat()
    updates["updated_by"] = current.get("email")
    await db.integrations.update_one({"_id": "zoho_books"}, {"$set": updates}, upsert=True)
    await _log_activity(current.get("email"), "zoho_books_creds_updated")
    return {"status": "saved"}


@api_router.post("/admin/integrations/zoho-books/test")
async def test_zoho_books_conn(current=Depends(require_admin)):
    """Try to exchange refresh_token → access_token and hit /organizations."""
    creds = await _get_books_creds()
    if not creds:
        raise HTTPException(400, "Vul eerst alle 4 velden in en sla op.")
    try:
        token = await _books_access_token(creds)
    except Exception as e:
        err = str(e)
        # Zoho returns "invalid_code" (their term) or "invalid_grant" when the
        # refresh_token doesn't match the client_id/secret pair, or when it has
        # been revoked. Translate to something the admin can act on.
        if "invalid_code" in err.lower() or "invalid_grant" in err.lower():
            raise HTTPException(400, (
                "Refresh token past niet bij deze Client ID/Secret. "
                "Voer de wizard opnieuw uit met de correcte Client ID + Client Secret van je Self Client — de token, ID en secret moeten van hetzelfde Zoho-client komen."
            ))
        if "invalid_client" in err.lower():
            raise HTTPException(400, "Client ID of Client Secret is onjuist voor dit datacenter.")
        raise HTTPException(400, f"Refresh token exchange faalde: {err}")
    accounts, base = _books_endpoints(creds["dc"])
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.get(
                f"{base}/organizations",
                headers={"Authorization": f"Zoho-oauthtoken {token}"},
            )
        r.raise_for_status()
        orgs = r.json().get("organizations", [])
        match = next((o for o in orgs if str(o.get("organization_id")) == creds["org_id"]), None)
        return {
            "status": "ok",
            "org_id": creds["org_id"],
            "org_matched": bool(match),
            "org_name": match.get("name") if match else "",
            "dc": creds["dc"],
        }
    except httpx.HTTPStatusError as e:
        raise HTTPException(400, f"Zoho API antwoordde met {e.response.status_code}: {e.response.text[:180]}")
    except Exception as e:
        raise HTTPException(500, f"Onbekende fout: {e}")


# ---------------------------------------------------------------------------
# Self-Client OAuth wizard — one-shot helper that turns a freshly generated
# `code` from https://api-console.zoho.eu into a permanent refresh_token, and
# also lists the visible organizations so the admin can pick their org_id in
# one click. This exists so admins never have to run curl themselves.
# ---------------------------------------------------------------------------
class ZohoBooksExchangeCode(BaseModel):
    code: str = Field(..., min_length=20, max_length=500)
    client_id: str = Field(..., min_length=10, max_length=200)
    client_secret: str = Field(..., min_length=10, max_length=200)
    dc: str = Field("eu", pattern=r"^(eu|com|in|com\.au)$")


@api_router.post("/admin/integrations/zoho-books/exchange-code")
async def zoho_books_exchange_code(payload: ZohoBooksExchangeCode, current=Depends(require_admin)):
    """Exchange a freshly-generated Self-Client `code` for a permanent
    refresh_token, then fetch the caller's visible organizations. Returns
    { refresh_token, organizations: [{organization_id, name}] } so the CMS
    wizard can auto-fill both fields. Does NOT persist anything yet — the
    normal Save flow (PUT /zoho-books) handles storage & encryption."""
    if current.get("role") not in {"super_admin", "admin", "beheerder"}:
        raise HTTPException(403, "Alleen beheerders mogen integraties instellen")
    accounts, base = _books_endpoints(payload.dc)
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.post(
                f"{accounts}/oauth/v2/token",
                data={
                    "grant_type": "authorization_code",
                    "client_id": payload.client_id.strip(),
                    "client_secret": payload.client_secret.strip(),
                    "code": payload.code.strip(),
                },
            )
        data = r.json()
        if r.status_code != 200 or "refresh_token" not in data:
            err = data.get("error") or data.get("message") or f"HTTP {r.status_code}"
            raise HTTPException(400, f"Kon geen refresh_token krijgen: {err}. Genereer een nieuwe code (deze is maar 10 min geldig).")
        refresh_token = data["refresh_token"]
        access_token = data.get("access_token")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"OAuth exchange faalde: {e}")

    # Immediately query /organizations so the admin can pick their org_id.
    organizations = []
    if access_token:
        try:
            async with httpx.AsyncClient(timeout=15) as c:
                orgs_resp = await c.get(
                    f"{base}/organizations",
                    headers={"Authorization": f"Zoho-oauthtoken {access_token}"},
                )
            if orgs_resp.status_code == 200:
                organizations = [
                    {"organization_id": str(o.get("organization_id")), "name": o.get("name")}
                    for o in orgs_resp.json().get("organizations", [])
                ]
        except Exception:
            # Non-fatal — admin can enter org_id manually.
            organizations = []
    await _log_activity(current.get("email"), "zoho_books_code_exchanged")
    return {"refresh_token": refresh_token, "organizations": organizations, "dc": payload.dc}


async def _books_access_token(creds: dict) -> str:
    """Exchange refresh_token → short-lived access_token (cached ~50min in memory)."""
    accounts, _ = _books_endpoints(creds["dc"])
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.post(
            f"{accounts}/oauth/v2/token",
            data={
                "refresh_token": creds["refresh_token"],
                "client_id": creds["client_id"],
                "client_secret": creds["client_secret"],
                "grant_type": "refresh_token",
            },
        )
    try:
        data = r.json()
    except Exception:
        data = {"error": f"non-json response (HTTP {r.status_code}): {r.text[:180]}"}
    tok = data.get("access_token") if isinstance(data, dict) else None
    if not tok:
        # Surface the actual Zoho error so the CMS can guide the admin.
        err = (data or {}).get("error") or (data or {}).get("message") or f"HTTP {r.status_code}"
        raise RuntimeError(str(err))
    return tok


async def _zoho_books_fetch(start, end) -> Optional[dict]:
    """Pull live invoice stats from Zoho Books for the given date window.
    Returns None if credentials are missing so the caller can fall back to mocks."""
    creds = await _get_books_creds()
    if not creds:
        return None
    try:
        token = await _books_access_token(creds)
        _, base = _books_endpoints(creds["dc"])
        params = {
            "organization_id": creds["org_id"],
            "date_start": start.strftime("%Y-%m-%d"),
            "date_end": end.strftime("%Y-%m-%d"),
            "per_page": 200,
        }
        headers = {"Authorization": f"Zoho-oauthtoken {token}"}
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.get(f"{base}/invoices", params=params, headers=headers)
        r.raise_for_status()
        invoices = r.json().get("invoices", [])
    except Exception as e:
        logger.warning(f"Zoho Books fetch failed, falling back to mock: {e}")
        return None

    invoiced_total = 0.0
    paid_total = 0.0
    outstanding = 0.0
    overdue = 0.0
    paid_count = 0
    sent_count = len(invoices)
    per_client: dict = {}

    for inv in invoices:
        total = float(inv.get("total") or 0)
        balance = float(inv.get("balance") or 0)
        inv_status = (inv.get("status") or "").lower()
        client = inv.get("customer_name") or "Onbekend"
        invoiced_total += total
        per_client[client] = per_client.get(client, 0.0) + total
        if inv_status == "paid":
            paid_total += total
            paid_count += 1
        elif inv_status == "overdue":
            overdue += balance
            outstanding += balance
        elif inv_status not in {"draft", "void"}:
            outstanding += balance

    top = sorted(per_client.items(), key=lambda x: x[1], reverse=True)[:5]
    return {
        "mocked": False,
        "invoiced_total_eur": round(invoiced_total, 2),
        "paid_total_eur": round(paid_total, 2),
        "outstanding_eur": round(outstanding, 2),
        "overdue_eur": round(overdue, 2),
        "invoices_sent": sent_count,
        "invoices_paid": paid_count,
        "top_clients": [{"name": n, "total_eur": round(t, 2)} for n, t in top],
    }


# ---------------------------------------------------------------------------
# Review Autopilot — scans Zoho Books for paid invoices and sends a bilingual
# review invite for each one exactly once. Runs every 15 min in the background.
# Idempotent: uses the `review_invites` collection (keyed on the invoice ref)
# so the same invoice never triggers a second email.
# ---------------------------------------------------------------------------
BOOKS_AUTOPILOT_INTERVAL_SECONDS = 15 * 60  # 15 min


async def _books_autopilot_scan_once() -> dict:
    """Fetch invoices with status=paid from Zoho Books, dedupe against past
    invites, and email new customers. Returns a summary dict."""
    result = {"scanned": 0, "invited": 0, "skipped": 0, "errors": []}
    creds = await _get_books_creds()
    if not creds:
        return result  # silently skip when not configured
    try:
        token = await _books_access_token(creds)
    except Exception as e:
        err_str = str(e)
        # Zoho returns "ACCESS_DENIED" or "Access Denied" when the OAuth
        # scope doesn't include ZohoBooks.fullaccess.all — turn this into an
        # actionable message the CMS can show verbatim.
        if "access_denied" in err_str.lower() or "access denied" in err_str.lower():
            err_str = (
                "Access Denied — je Zoho Self-Client scope bevat geen "
                "'ZohoBooks.fullaccess.all'. Herhaal de refresh-token wizard "
                "met de juiste scope (api-console → Generate Code)."
            )
        result["errors"].append(f"token exchange failed: {err_str}")
        return result
    _, base = _books_endpoints(creds["dc"])
    # Pull the last 90 days of paid invoices — new-only dedupe handles the rest.
    end = datetime.now(timezone.utc).date()
    start = end - timedelta(days=90)
    params = {
        "organization_id": creds["org_id"],
        "status": "paid",
        "date_start": start.strftime("%Y-%m-%d"),
        "date_end": end.strftime("%Y-%m-%d"),
        "per_page": 200,
    }
    headers = {"Authorization": f"Zoho-oauthtoken {token}"}
    try:
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.get(f"{base}/invoices", params=params, headers=headers)
        r.raise_for_status()
        invoices = r.json().get("invoices", [])
    except Exception as e:
        result["errors"].append(f"invoices fetch failed: {e}")
        return result

    result["scanned"] = len(invoices)
    # Import inside function to avoid circular-import surprises during startup.
    from review_invites import send_manual_invite

    for inv in invoices:
        inv_id = str(inv.get("invoice_id") or "")
        if not inv_id:
            continue
        # Only paid invoices with a customer email — dedupe on invoice_id.
        ref = f"zohobooks:{inv_id}"
        if await db.review_invites.find_one({"project_id": ref}):
            result["skipped"] += 1
            continue
        email = (inv.get("email") or inv.get("customer_email") or "").strip().lower()
        name = inv.get("customer_name") or "PearBlue klant"
        if not email:
            # Fetch full invoice for missing email (list endpoint sometimes omits it)
            try:
                async with httpx.AsyncClient(timeout=15) as c:
                    detail_resp = await c.get(f"{base}/invoices/{inv_id}", params={"organization_id": creds["org_id"]}, headers=headers)
                if detail_resp.status_code == 200:
                    detail = detail_resp.json().get("invoice", {}) or {}
                    contact_persons = detail.get("contact_persons") or []
                    if contact_persons:
                        email = (contact_persons[0].get("email") or "").strip().lower()
            except Exception:
                pass
        if not email:
            # Record a stub so we don't retry endlessly.
            await db.review_invites.insert_one({
                "project_id": ref,
                "project_name": f"Invoice {inv.get('invoice_number', inv_id)}",
                "email": None,
                "sent_at": None,
                "delivered": False,
                "error": "no-email",
                "source": "zoho_books_autopilot",
                "recorded_at": datetime.now(timezone.utc).isoformat(),
            })
            result["skipped"] += 1
            continue
        try:
            out = await send_manual_invite(
                db, _send_email,
                email=email,
                name=name,
                subject_ref=ref,
            )
            if out.get("delivered"):
                result["invited"] += 1
            else:
                result["errors"].append(f"invoice {inv_id}: send failed → {email}")
        except Exception as e:
            result["errors"].append(f"invoice {inv_id}: {e}")
    return result


async def _try_acquire_lock(name: str, ttl_seconds: int = 600) -> bool:
    """Simple MongoDB advisory lock — insert a doc keyed on `name` that
    auto-expires after `ttl_seconds`. Returns True when this worker won the
    race, False when another replica already holds it. TTL index on `expires_at`
    ensures stuck locks vaporize automatically."""
    now = datetime.now(timezone.utc)
    expires = now + timedelta(seconds=ttl_seconds)
    try:
        await db.advisory_locks.insert_one({
            "_id": name,
            "acquired_at": now,
            "expires_at": expires,
        })
        return True
    except Exception:
        # Duplicate key = someone already holds it. Check if it's stale.
        existing = await db.advisory_locks.find_one({"_id": name})
        if existing and existing.get("expires_at") and existing["expires_at"] < now:
            # Stale — take it over.
            await db.advisory_locks.replace_one(
                {"_id": name},
                {"_id": name, "acquired_at": now, "expires_at": expires},
            )
            return True
        return False


async def _release_lock(name: str):
    try:
        await db.advisory_locks.delete_one({"_id": name})
    except Exception:
        pass


async def _books_autopilot_loop():
    """Background task: run the scanner every 15 min forever.
    Uses a MongoDB advisory lock so multiple backend replicas don't hammer
    Zoho concurrently. Also persists the last run summary to
    `books_autopilot_status` so the CMS can surface it."""
    logger.info(f"Zoho Books review-autopilot started (interval={BOOKS_AUTOPILOT_INTERVAL_SECONDS}s)")
    # Small delay so the app fully boots (esp. IMAP) before we hammer Zoho.
    await asyncio.sleep(60)
    while True:
        try:
            got_lock = await _try_acquire_lock("books_autopilot", ttl_seconds=BOOKS_AUTOPILOT_INTERVAL_SECONDS - 30)
            if got_lock:
                r = await _books_autopilot_scan_once()
                await db.books_autopilot_status.replace_one(
                    {"_id": "last_run"},
                    {
                        "_id": "last_run",
                        "at": datetime.now(timezone.utc).isoformat(),
                        "trigger": "auto",
                        **r,
                    },
                    upsert=True,
                )
                if r.get("invited") or r.get("errors"):
                    logger.info(f"Books review-autopilot: {r}")
                # Do NOT release the lock — its TTL will expire naturally, which
                # prevents an eager loop from re-triggering scans back-to-back.
        except Exception as e:
            logger.error(f"Books review-autopilot crashed: {e}")
        await asyncio.sleep(BOOKS_AUTOPILOT_INTERVAL_SECONDS)


@api_router.post("/admin/reviews/scan-books-invoices")
async def admin_scan_books_invoices(current=Depends(require_admin)):
    """Manual trigger — force one scan of Zoho Books paid invoices and return
    the summary immediately (does not wait for the background timer). Persists
    the run so the CMS can display it as the 'last run' status."""
    r = await _books_autopilot_scan_once()
    await db.books_autopilot_status.replace_one(
        {"_id": "last_run"},
        {
            "_id": "last_run",
            "at": datetime.now(timezone.utc).isoformat(),
            "trigger": "manual",
            "triggered_by": current.get("email"),
            **r,
        },
        upsert=True,
    )
    return r


@api_router.get("/admin/reviews/books-autopilot-status")
async def admin_books_autopilot_status(current=Depends(require_admin)):
    """Return the last run summary of the Books-invoice review autopilot so
    the CMS can show a green/red status chip + last-error tooltip."""
    doc = await db.books_autopilot_status.find_one({"_id": "last_run"}) or {}
    doc.pop("_id", None)
    return doc


@api_router.get("/admin/reviews/books-autopilot-weekly")
async def admin_books_autopilot_weekly(days: int = 7, current=Depends(require_admin)):
    """Weekly recap of the Books review-autopilot activity.
    Aggregates the last `days` days of `review_invites` records + the current
    last-run status doc so the CMS can render a summary card with invites
    sent, invoices scanned, delivery success rate and any errors seen."""
    days = max(1, min(days, 90))
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    # All autopilot-sourced invites in the window (delivered + skipped/no-email stubs)
    invites = await db.review_invites.find(
        {"source": "zoho_books_autopilot", "recorded_at": {"$gte": since}},
        {"_id": 0},
    ).sort("recorded_at", -1).to_list(1000)
    delivered = [i for i in invites if i.get("delivered")]
    skipped = [i for i in invites if not i.get("delivered")]
    errors = [i for i in invites if i.get("error") and i.get("error") != "no-email"]
    # Approximate "invoices scanned" from status doc — it holds the latest scan
    # total but not a rolling sum; expose the latest run summary alongside.
    last_run = await db.books_autopilot_status.find_one({"_id": "last_run"}) or {}
    last_run.pop("_id", None)
    # Per-day sparkline (delivered vs skipped)
    per_day: Dict[str, Dict[str, int]] = {}
    for i in invites:
        d = (i.get("recorded_at") or "")[:10] or "unknown"
        b = per_day.setdefault(d, {"delivered": 0, "skipped": 0})
        b["delivered" if i.get("delivered") else "skipped"] += 1
    per_day_list = [{"date": k, **v} for k, v in sorted(per_day.items())]
    return {
        "range_days": days,
        "since": since,
        "invites_total": len(invites),
        "invites_delivered": len(delivered),
        "invites_skipped": len(skipped),
        "invites_errored": len(errors),
        "delivery_rate": round(len(delivered) / len(invites) * 100, 1) if invites else 0.0,
        "per_day": per_day_list,
        "recent_errors": [
            {"at": i.get("recorded_at"), "email": i.get("email"), "error": i.get("error"), "ref": i.get("project_id")}
            for i in errors[:10]
        ],
        "last_run": last_run,
    }


@api_router.get("/admin/search")
async def admin_global_search(q: str = "", limit: int = 20, current=Depends(require_admin)):
    """Global CMS search across messages, portal-registrations, reviews and
    feedback. Case-insensitive substring match on name/email/subject/message +
    exact `ticket_ref` shortcut. Returns a mixed list of hits with a `kind`
    tag and a `target` deep-link so the frontend can route directly."""
    q = (q or "").strip()
    if len(q) < 2:
        return {"query": q, "hits": []}
    esc = _re.escape(q)
    rx = {"$regex": esc, "$options": "i"}
    limit = max(1, min(limit, 50))

    hits: List[Dict[str, Any]] = []

    # 1) Messages / tickets — search subject, name, email, message, ticket_ref
    msg_filter = {
        "$or": [
            {"ticket_ref": {"$regex": f"^{esc}$", "$options": "i"}},
            {"subject": rx},
            {"name": rx},
            {"email": rx},
            {"message": rx},
        ]
    }
    async for m in db.contact_messages.find(msg_filter, {"_id": 0}).sort("created_at", -1).limit(limit):
        hits.append({
            "kind": "message",
            "id": m.get("id"),
            "title": m.get("subject") or "(geen onderwerp)",
            "subtitle": f"{m.get('name', '')} — {m.get('email', '')}",
            "ref": m.get("ticket_ref"),
            "created_at": m.get("created_at"),
            "target": f"/admin/messages/{m.get('id')}",
        })

    # 2) Portal registrations — name/email/company/message
    reg_filter = {
        "$or": [{"name": rx}, {"email": rx}, {"company": rx}, {"message": rx}],
    }
    async for r in db.portal_registrations.find(reg_filter, {"_id": 0}).sort("created_at", -1).limit(limit):
        hits.append({
            "kind": "portal",
            "id": r.get("id"),
            "title": r.get("name") or r.get("email"),
            "subtitle": f"{r.get('company') or '—'} · {r.get('status', 'pending')}",
            "ref": None,
            "created_at": r.get("created_at"),
            "target": "/admin/registrations",
        })

    # 3) Reviews — name/company/quote
    rev_filter = {"$or": [{"name": rx}, {"company": rx}, {"quote": rx}]}
    async for r in db.reviews.find(rev_filter, {"_id": 0}).sort("created_at", -1).limit(limit):
        hits.append({
            "kind": "review",
            "id": r.get("id"),
            "title": f"⭐ {r.get('rating', 0)} — {r.get('name', '')}",
            "subtitle": (r.get("quote") or "")[:120],
            "ref": None,
            "created_at": r.get("created_at"),
            "target": "/admin/reviews",
        })

    # 4) Feedback — name/email/comment
    fb_filter = {"$or": [{"name": rx}, {"email": rx}, {"comment": rx}]}
    async for f in db.feedback.find(fb_filter, {"_id": 0}).sort("created_at", -1).limit(limit):
        hits.append({
            "kind": "feedback",
            "id": f.get("id"),
            "title": f.get("name") or f.get("email") or "(anoniem)",
            "subtitle": (f.get("comment") or "")[:120],
            "ref": None,
            "created_at": f.get("created_at"),
            "target": "/admin/feedback",
        })

    hits.sort(key=lambda h: h.get("created_at") or "", reverse=True)
    return {"query": q, "hits": hits[: limit * 2]}


@api_router.get("/admin/financials")
async def financials_dashboard(
    period: str = "30d",
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    current=Depends(require_permission("financials")),
):
    start, end = _range_from_period(period, date_from, date_to)

    # ---- Emergent AI costs — real message count, estimated cost like /chat/stats ----
    chat_q = {
        "created_at": {"$gte": start.isoformat(), "$lte": end.isoformat()},
    }
    total_msgs = await db.chat_messages.count_documents(chat_q)
    avg_tokens_per_msg = 800
    input_cost_per_mtok = 3.0
    output_cost_per_mtok = 15.0
    total_tokens = total_msgs * avg_tokens_per_msg
    input_tokens = total_tokens * 0.3
    output_tokens = total_tokens * 0.7
    est_usd = (input_tokens * input_cost_per_mtok + output_tokens * output_cost_per_mtok) / 1_000_000
    est_eur = est_usd * 0.92
    est_credits = est_usd * 100

    days_span = max(1, (end - start).days or 1)

    # ---- Zoho Books stats — live if credentials configured in CMS, else mocked ----
    zoho_books = await _zoho_books_fetch(start, end)
    if not zoho_books:
        zoho_books = {
            "mocked": True,
            "reason": "zoho_books_not_wired",
            "invoiced_total_eur": round(days_span * 145.0, 2),
            "paid_total_eur": round(days_span * 118.0, 2),
            "outstanding_eur": round(days_span * 27.0, 2),
            "overdue_eur": round(days_span * 8.5, 2),
            "invoices_sent": days_span * 3,
            "invoices_paid": days_span * 2,
            "top_clients": [
                {"name": "Voorbeeld Klant BV", "total_eur": round(days_span * 45.0, 2)},
                {"name": "Demo Stichting", "total_eur": round(days_span * 32.0, 2)},
                {"name": "Testbedrijf", "total_eur": round(days_span * 24.0, 2)},
            ],
        }

    return {
        "period": period,
        "range": {"from": start.isoformat(), "to": end.isoformat(), "days": days_span},
        "emergent_ai": {
            "messages": total_msgs,
            "estimated_input_tokens": int(input_tokens),
            "estimated_output_tokens": int(output_tokens),
            "estimated_usd": round(est_usd, 4),
            "estimated_eur": round(est_eur, 4),
            "estimated_credits": round(est_credits, 2),
            "note": "Schatting op basis van $3/1M input + $15/1M output tokens (Claude Sonnet 4.6). Werkelijke Emergent-verbruik zichtbaar in Emergent Profile → Universal Key.",
        },
        "zoho_books": zoho_books,
        "totals": {
            "combined_costs_eur": round(est_eur, 2),
            "combined_income_eur": zoho_books["paid_total_eur"],
            "estimated_margin_eur": round(zoho_books["paid_total_eur"] - est_eur, 2),
        },
    }


# ---------------------------------------------------------------------------
# Chat / Ticket smiley rating (1-5) + analytics
# ---------------------------------------------------------------------------
class ChatRating(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=200)
    rating: int = Field(..., ge=1, le=5)
    comment: Optional[str] = Field(None, max_length=1000)
    source: Optional[str] = Field("chat", pattern="^(chat|ticket|handoff)$")


@api_router.post("/chat/rating")
async def submit_chat_rating(payload: ChatRating, request: Request):
    doc = {
        "id": str(uuid.uuid4()),
        "session_id": payload.session_id,
        "rating": payload.rating,
        "comment": (payload.comment or "").strip(),
        "source": payload.source or "chat",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "ip": _client_ip(request) if request else "",
    }
    await db.chat_ratings.insert_one(doc)
    doc.pop("_id", None)
    return {"status": "saved", "id": doc["id"]}


@api_router.get("/admin/chat/ratings")
async def chat_ratings_stats(days: int = 30, current=Depends(require_admin)):
    start = datetime.now(timezone.utc) - timedelta(days=max(1, min(days, 1825)))
    docs = await db.chat_ratings.find(
        {"created_at": {"$gte": start.isoformat()}}, {"_id": 0}
    ).sort("created_at", -1).to_list(1000)
    counts = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    total = 0
    total_score = 0
    per_day = defaultdict(int)
    per_day_score = defaultdict(lambda: [0, 0])  # [total, count]
    for d in docs:
        r = int(d.get("rating") or 0)
        if r < 1 or r > 5: continue
        counts[r] += 1
        total += 1
        total_score += r
        day = (d.get("created_at") or "")[:10]
        per_day[day] += 1
        per_day_score[day][0] += r
        per_day_score[day][1] += 1
    avg = round(total_score / total, 2) if total else None
    return {
        "days": days,
        "total": total,
        "avg": avg,
        "counts": counts,
        "per_day": [
            {"date": d, "count": per_day[d], "avg": round(per_day_score[d][0] / per_day_score[d][1], 2) if per_day_score[d][1] else 0}
            for d in sorted(per_day.keys())
        ],
        "recent": docs[:25],
    }


# ============================================================================
# Portal Documents — admin uploads client documents (contracts / files) that
# the client can then download from the "Documenten" tab in the portal.
# Docs are stored in MongoDB as base64 blobs (same pattern used by contact
# message attachments) so we don't need object storage yet.
# ============================================================================

def _current_portal_email(request: Request) -> str:
    """Resolve the currently signed-in portal client's email. Zoho session lives
    in `request.session['portal_user_id']` and matches `zoho_users.zoho_user_id`."""
    uid = request.session.get("portal_user_id") if hasattr(request, "session") else None
    if not uid:
        raise HTTPException(401, "Not signed in to the client portal")
    return uid  # our uid is the email address already


@api_router.get("/portal/documents")
async def portal_documents_list(request: Request):
    """List documents visible to the currently signed-in portal client."""
    email = _current_portal_email(request)
    docs = await db.portal_documents.find(
        {"user_email": email.lower()},
        {"_id": 0, "content_base64": 0},
    ).sort("uploaded_at", -1).to_list(200)
    return {"documents": docs}


@api_router.get("/portal/documents/{doc_id}/download")
async def portal_documents_download(doc_id: str, request: Request):
    email = _current_portal_email(request)
    doc = await db.portal_documents.find_one({"id": doc_id, "user_email": email.lower()})
    if not doc:
        raise HTTPException(404, "Document not found")
    try:
        raw = base64.b64decode(doc.get("content_base64", ""))
    except Exception:
        raise HTTPException(500, "Document is corrupt")
    filename = doc.get("filename") or "document"
    return Response(
        content=raw,
        media_type=doc.get("mime_type") or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@api_router.get("/admin/portal/documents")
async def admin_portal_documents_list(user_email: Optional[str] = None, current=Depends(require_permission("users"))):
    q = {}
    if user_email:
        q["user_email"] = user_email.lower()
    docs = await db.portal_documents.find(q, {"_id": 0, "content_base64": 0}).sort("uploaded_at", -1).to_list(500)
    return {"documents": docs}


@api_router.post("/admin/portal/documents")
async def admin_portal_documents_upload(
    user_email: str = Query(..., description="Email of the portal client this document belongs to"),
    doc_type: str = Query("contract", pattern="^(contract|invoice|other)$"),
    label: Optional[str] = Query(None, max_length=200),
    file: UploadFile = File(...),
    current=Depends(require_permission("users")),
):
    raw = await file.read()
    if len(raw) > 20 * 1024 * 1024:
        raise HTTPException(413, "File too large (max 20 MB)")
    doc = {
        "id": str(uuid.uuid4()),
        "user_email": user_email.lower(),
        "filename": file.filename or "document",
        "mime_type": file.content_type or "application/octet-stream",
        "size": len(raw),
        "doc_type": doc_type,
        "label": (label or "").strip() or (file.filename or "Document"),
        "content_base64": base64.b64encode(raw).decode("ascii"),
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
        "uploaded_by": current.get("email"),
    }
    await db.portal_documents.insert_one(doc)
    await _log_activity(current.get("email"), "portal_document_upload", target=user_email.lower(), meta={"filename": doc["filename"], "size": len(raw)})
    return {"id": doc["id"], "filename": doc["filename"], "size": doc["size"]}


@api_router.delete("/admin/portal/documents/{doc_id}")
async def admin_portal_documents_delete(doc_id: str, current=Depends(require_permission("users"))):
    res = await db.portal_documents.delete_one({"id": doc_id})
    if res.deleted_count == 0:
        raise HTTPException(404, "Document not found")
    await _log_activity(current.get("email"), "portal_document_delete", target=doc_id)
    return {"deleted": True}


# ---------------------------------------------------------------------------
# AI translation utility — used by CMS "AI vertaal" buttons on Portfolio &
# Feedback forms. Translates a piece of NL/EN content to the other language
# using Claude Sonnet 4.6 via Emergent LLM Key.
# Rate limit: configurable via site settings (`ai_translate_limit_per_minute`,
# default 30). Enforced per admin email in a rolling 60-second window.
# ---------------------------------------------------------------------------
class AiTranslatePayload(BaseModel):
    text: str = Field(..., min_length=1, max_length=8000)
    source_lang: str = Field("nl", pattern=r"^(nl|en)$")
    target_lang: str = Field("en", pattern=r"^(nl|en)$")


AI_TRANSLATE_DEFAULT_LIMIT = 30


async def _get_ai_translate_limit() -> int:
    """Fetch the per-minute per-admin rate limit from site_settings.
    Falls back to 30 when the field is missing or invalid."""
    try:
        s = await db.site_settings.find_one({}, {"ai_translate_limit_per_minute": 1}) or {}
        v = int(s.get("ai_translate_limit_per_minute") or AI_TRANSLATE_DEFAULT_LIMIT)
        return max(1, min(v, 500))  # clamp 1..500
    except Exception:
        return AI_TRANSLATE_DEFAULT_LIMIT


async def _ai_translate_count_recent(admin_email: str, window_start: float) -> int:
    """Count how many successful AI translate hits `admin_email` has in the
    rolling 60-second window. Persisted in the `ai_translate_hits` collection
    so it survives backend restarts and works across replicas."""
    return await db.ai_translate_hits.count_documents({
        "email": admin_email,
        "ts": {"$gt": window_start},
    })


async def _ai_translate_record_hit(admin_email: str, now_ts: float):
    """Persist one successful AI translate call. Old entries are lazily
    pruned inside the same call to keep the collection small."""
    await db.ai_translate_hits.insert_one({
        "email": admin_email,
        "ts": now_ts,
        "created_at": datetime.now(timezone.utc),
    })
    # Prune entries older than 5 minutes for this admin (safety margin).
    prune_before = now_ts - 300.0
    await db.ai_translate_hits.delete_many({
        "email": admin_email,
        "ts": {"$lt": prune_before},
    })


@api_router.post("/admin/ai/translate")
async def admin_ai_translate(payload: AiTranslatePayload, current=Depends(require_admin)):
    """Translate short admin content (project title/description, review quote, etc.)
    between NL and EN. Uses the shared Emergent LLM key + Claude Sonnet 4.6.
    Returns 503 when the key is not configured, 429 when the admin has exceeded
    the per-minute rate limit. Rate limit is persisted in MongoDB so it
    survives restarts / works across replicas."""
    if not EMERGENT_LLM_KEY:
        raise HTTPException(status_code=503, detail="AI translation not configured (missing EMERGENT_LLM_KEY)")
    # Per-admin rolling 60s rate limit — protects EMERGENT_LLM_KEY budget from
    # runaway loops (bulk-translate scripts, misbehaving UI code, etc.).
    admin_email = (current.get("email") or "").lower() or "anonymous"
    limit = await _get_ai_translate_limit()
    now_ts = time.time()
    window_start = now_ts - 60.0
    hits_used = await _ai_translate_count_recent(admin_email, window_start)
    if hits_used >= limit:
        # Find the oldest still-counting hit so we can tell the client the earliest safe retry time.
        oldest = await db.ai_translate_hits.find(
            {"email": admin_email, "ts": {"$gt": window_start}},
            {"_id": 0, "ts": 1},
        ).sort("ts", 1).limit(1).to_list(1)
        retry_after = 60
        if oldest:
            retry_after = max(1, int(round(60 - (now_ts - oldest[0]["ts"]))))
        raise HTTPException(
            status_code=429,
            detail={
                "message": f"AI translate rate limit ({limit}/min) exceeded.",
                "message_en": f"AI translate rate limit ({limit}/min) exceeded.",
                "retry_after_seconds": retry_after,
                "limit": limit,
            },
            headers={"Retry-After": str(retry_after)},
        )
    if payload.source_lang == payload.target_lang:
        # Do not count same-lang short-circuits against the budget.
        return {"translated": payload.text, "source_lang": payload.source_lang, "target_lang": payload.target_lang}
    src = "Dutch (Nederlands)" if payload.source_lang == "nl" else "English"
    tgt = "English" if payload.target_lang == "en" else "Dutch (Nederlands)"
    system_prompt = (
        f"You are a professional {src}→{tgt} translator for a Dutch ICT & media agency (PearBlue). "
        f"Translate the user's text preserving tone, punctuation and simple markdown. "
        f"Do NOT add any commentary, explanation or quotes — return ONLY the translated text."
    )
    try:
        session_id = f"admin-translate-{uuid.uuid4().hex[:12]}"
        chat = LlmChat(
            api_key=EMERGENT_LLM_KEY,
            session_id=session_id,
            system_message=system_prompt,
        ).with_model("anthropic", "claude-sonnet-4-6")
        response = await chat.send_message(UserMessage(text=payload.text))
        translated = response if isinstance(response, str) else str(response)
        translated = translated.strip()
        # Strip surrounding quotes the model sometimes adds
        if len(translated) >= 2 and translated[0] in "\"'" and translated[-1] in "\"'":
            translated = translated[1:-1].strip()
        # Record the hit only on success so failing calls don't punish the admin.
        await _ai_translate_record_hit(admin_email, now_ts)
        return {
            "translated": translated,
            "source_lang": payload.source_lang,
            "target_lang": payload.target_lang,
            "remaining": max(0, limit - (hits_used + 1)),
            "limit": limit,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"AI translate failed: {e}")
        raise HTTPException(status_code=500, detail=f"Translation failed: {e}")


# ---------- Company roadmap (About page timeline) ----------
# Curated Lucide-react icon whitelist the CMS may choose from. Keep this list
# aligned with `ROADMAP_ICONS` in `/app/frontend/src/data/roadmapIcons.js`.
ROADMAP_ICON_WHITELIST = [
    "Globe", "Wand2", "Smartphone", "Tablet", "Gamepad2", "Cpu",
    "Rocket", "Sparkles", "Palette", "ShieldCheck", "Wrench",
    "Layers", "Star", "Trophy", "Award", "Package", "Zap", "Brain",
    "Cloud", "Code", "Database", "MessageCircle", "Lock", "Leaf",
]


_SEED_ROADMAP = [
    {
        "seed_id": "achieved-website",
        "icon": "Globe",
        "title_nl": "PearBlue website live",
        "title_en": "PearBlue website live",
        "description_nl": "Onze eigen tweetalige site (NL/EN) met portfolio, klantportaal, AI-chatbot, prijslijst en volledig CMS.",
        "description_en": "Our own bilingual site (NL/EN) with portfolio, client portal, AI chatbot, pricing and full CMS.",
        "status": "achieved",
        "order": 10,
        "date_label": "2026 · Live",
    },
    {
        "seed_id": "planned-website-builder",
        "icon": "Wand2",
        "title_nl": "Live Website Builder",
        "title_en": "Live Website Builder",
        "description_nl": "Klanten bouwen live hun eigen website in de browser met AI-assistentie en onze pear-templates.",
        "description_en": "Customers build their own website live in the browser with AI assistance and our pear templates.",
        "status": "planned",
        "order": 20,
        "date_label": "2026 · Q3",
    },
    {
        "seed_id": "planned-pear-phone",
        "icon": "Smartphone",
        "title_nl": "PearPhone",
        "title_en": "PearPhone",
        "description_nl": "Eigen smartphone op basis van Android + Pear UI, met aankoppelbare game-controllers aan de zijkanten.",
        "description_en": "Our own smartphone based on Android + Pear UI, with attachable game controllers on the sides.",
        "status": "planned",
        "order": 30,
        "date_label": "2027",
    },
    {
        "seed_id": "planned-pear-tablet",
        "icon": "Tablet",
        "title_nl": "PearTab",
        "title_en": "PearTab",
        "description_nl": "Tablet op basis van Pear OS, met dezelfde aankoppelbare controllers voor gamers en creators onderweg.",
        "description_en": "Tablet powered by Pear OS with the same attachable controllers for gamers and creators on the go.",
        "status": "planned",
        "order": 40,
        "date_label": "2027",
    },
    {
        "seed_id": "planned-pear-os",
        "icon": "Cpu",
        "title_nl": "Pear OS",
        "title_en": "Pear OS",
        "description_nl": "Eigen besturingssysteem met bijpassend Pear-logo — privacy-first, opensource-hart, tuned voor PearPhone en PearTab.",
        "description_en": "Our own operating system with matching Pear logo — privacy-first, open-source at heart, tuned for PearPhone and PearTab.",
        "status": "planned",
        "order": 50,
        "date_label": "2028",
    },
]


async def seed_roadmap():
    """One-shot: seed the company roadmap timeline if the collection is empty.

    Idempotent — subsequent boots leave the collection untouched (so admin
    edits/deletes stick). Uses `seed_id` as a stable marker for legacy
    reference; admins may safely delete seeded rows.
    """
    try:
        existing = await db.roadmap_items.count_documents({})
        if existing > 0:
            return
        now = datetime.now(timezone.utc).isoformat()
        for item in _SEED_ROADMAP:
            doc = {
                "id": str(uuid.uuid4()),
                "seed_id": item["seed_id"],
                "icon": item["icon"],
                "title_nl": item["title_nl"],
                "title_en": item["title_en"],
                "description_nl": item["description_nl"],
                "description_en": item["description_en"],
                "status": item["status"],
                "order": item["order"],
                "date_label": item["date_label"],
                "created_at": now,
            }
            await db.roadmap_items.insert_one(doc)
        logger.info("Roadmap seeded.")
    except Exception as e:
        logger.warning(f"Roadmap seed failed: {e}")


@api_router.get("/site/roadmap")
async def public_roadmap():
    """Public roadmap timeline used by the /over-ons page. Split into
    achieved + planned buckets, each sorted by `order` then `created_at`."""
    items = await db.roadmap_items.find({}, {"_id": 0}).to_list(200)
    items.sort(key=lambda x: (x.get("order", 0), x.get("created_at", "")))
    achieved = [i for i in items if i.get("status") == "achieved"]
    planned = [i for i in items if i.get("status") != "achieved"]
    return {"achieved": achieved, "planned": planned}


@api_router.get("/site/roadmap-icons")
async def public_roadmap_icons():
    """Returns the whitelist of Lucide-react icon names the CMS may pick.
    Kept public so the CMS form can render an icon-picker without auth
    plumbing — the values themselves are non-sensitive."""
    return {"icons": ROADMAP_ICON_WHITELIST}


@api_router.get("/admin/roadmap")
async def admin_list_roadmap(current=Depends(require_admin)):
    items = await db.roadmap_items.find({}, {"_id": 0}).to_list(500)
    items.sort(key=lambda x: (x.get("order", 0), x.get("created_at", "")))
    return items


@api_router.post("/admin/roadmap", response_model=RoadmapItem)
async def admin_create_roadmap(payload: RoadmapItemCreate, current=Depends(require_admin)):
    if payload.icon not in ROADMAP_ICON_WHITELIST:
        raise HTTPException(status_code=400, detail=f"Icon '{payload.icon}' niet toegestaan.")
    item = RoadmapItem(**payload.model_dump())
    doc = item.model_dump()
    doc["created_at"] = doc["created_at"].isoformat()
    await db.roadmap_items.insert_one(doc)
    await _log_activity(current.get("email"), "roadmap.create", item.id, {"title_nl": item.title_nl})
    return item


@api_router.patch("/admin/roadmap/{item_id}")
async def admin_update_roadmap(item_id: str, patch: RoadmapItemUpdate, current=Depends(require_admin)):
    updates = {k: v for k, v in patch.model_dump(exclude_unset=True).items() if v is not None}
    if "icon" in updates and updates["icon"] not in ROADMAP_ICON_WHITELIST:
        raise HTTPException(status_code=400, detail=f"Icon '{updates['icon']}' niet toegestaan.")
    if not updates:
        raise HTTPException(status_code=400, detail="Geen wijzigingen aangeleverd.")
    res = await db.roadmap_items.update_one({"id": item_id}, {"$set": updates})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Roadmap item niet gevonden.")
    doc = await db.roadmap_items.find_one({"id": item_id}, {"_id": 0})
    await _log_activity(current.get("email"), "roadmap.update", item_id, updates)
    return doc


@api_router.delete("/admin/roadmap/{item_id}")
async def admin_delete_roadmap(item_id: str, current=Depends(require_admin)):
    res = await db.roadmap_items.delete_one({"id": item_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Roadmap item niet gevonden.")
    await _log_activity(current.get("email"), "roadmap.delete", item_id)
    return {"ok": True}


@api_router.put("/admin/roadmap/reorder")
async def admin_reorder_roadmap(payload: Dict[str, Any], current=Depends(require_admin)):
    """Body: `{ order: [{id, order}, ...] }`. Bulk-updates the sort key."""
    order = payload.get("order") or []
    if not isinstance(order, list):
        raise HTTPException(status_code=400, detail="`order` moet een lijst zijn.")
    for row in order:
        if not isinstance(row, dict) or "id" not in row or "order" not in row:
            continue
        await db.roadmap_items.update_one({"id": row["id"]}, {"$set": {"order": int(row["order"])}})
    await _log_activity(current.get("email"), "roadmap.reorder", None, {"count": len(order)})
    return {"ok": True, "updated": len(order)}


# ---------- Pricing catalog (CMS-editable, powers /prijslijst + calculator) ----------
from pricing_seed import PRICING_SEED, PRICING_CATEGORIES  # noqa: E402

# Whitelisted unit strings — must stay in sync with the frontend UNIT_LABEL map.
PRICING_UNIT_WHITELIST = {
    "eenmalig", "per_maand", "per_uur", "per_stuk", "per_taal",
    "per_machine_maand", "per_module", "per_20_items", "vanaf",
}


async def seed_pricing():
    """One-shot: seed the pricing catalog if the collection is empty.
    Idempotent — subsequent boots leave admin edits/deletes untouched."""
    try:
        # Seed items
        if await db.pricing_items.count_documents({}) == 0:
            now = datetime.now(timezone.utc).isoformat()
            for item in PRICING_SEED:
                doc = {"id": str(uuid.uuid4()), "created_at": now, **item}
                await db.pricing_items.insert_one(doc)
            logger.info(f"Pricing catalog seeded ({len(PRICING_SEED)} items).")
        # Seed categories (separate collection so the CMS can CRUD them)
        if await db.pricing_categories.count_documents({}) == 0:
            now = datetime.now(timezone.utc).isoformat()
            for cat in PRICING_CATEGORIES:
                doc = {"id": str(uuid.uuid4()), "created_at": now, **cat}
                await db.pricing_categories.insert_one(doc)
            logger.info(f"Pricing categories seeded ({len(PRICING_CATEGORIES)} categories).")
    except Exception as e:
        logger.warning(f"Pricing seed failed: {e}")


async def _fetch_pricing_categories():
    """Loads categories from Mongo, falls back to the seed constant if the
    collection is somehow empty (defensive)."""
    docs = await db.pricing_categories.find({}, {"_id": 0}).to_list(200)
    if not docs:
        return PRICING_CATEGORIES
    docs.sort(key=lambda x: (x.get("service", ""), x.get("order", 100)))
    return docs


@api_router.get("/site/pricing")
async def public_pricing():
    """Public pricing catalog + category labels used by /prijslijst and the
    calculator. Returned shape is stable — the frontend hydrates its
    `PRICING` array from this endpoint (falls back to bundled static data)."""
    items = await db.pricing_items.find({}, {"_id": 0}).to_list(1000)
    items.sort(key=lambda x: (x.get("service", ""), x.get("cat", ""), x.get("order", 100)))
    return {
        "categories": await _fetch_pricing_categories(),
        "items": items,
    }


# ----- Category CRUD (admin) -----
@api_router.get("/admin/pricing/categories")
async def admin_list_pricing_categories(current=Depends(require_admin)):
    return await _fetch_pricing_categories()


@api_router.post("/admin/pricing/categories", response_model=PricingCategory)
async def admin_create_pricing_category(payload: PricingCategoryCreate, current=Depends(require_admin)):
    existing = await db.pricing_categories.find_one({"key": payload.key})
    if existing:
        raise HTTPException(status_code=400, detail=f"Categorie-sleutel '{payload.key}' bestaat al.")
    cat = PricingCategory(**payload.model_dump())
    doc = cat.model_dump()
    doc["created_at"] = doc["created_at"].isoformat()
    await db.pricing_categories.insert_one(doc)
    await _log_activity(current.get("email"), "pricing_category.create", cat.id, {"key": cat.key})
    return cat


@api_router.patch("/admin/pricing/categories/{cat_id}")
async def admin_update_pricing_category(cat_id: str, patch: PricingCategoryUpdate, current=Depends(require_admin)):
    updates = {k: v for k, v in patch.model_dump(exclude_unset=True).items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="Geen wijzigingen aangeleverd.")
    current_doc = await db.pricing_categories.find_one({"id": cat_id})
    if not current_doc:
        raise HTTPException(status_code=404, detail="Categorie niet gevonden.")
    old_key = current_doc.get("key")
    new_key = updates.get("key")
    # Guard against key-collision on rename
    if new_key and new_key != old_key:
        clash = await db.pricing_categories.find_one({"key": new_key})
        if clash:
            raise HTTPException(status_code=400, detail=f"Categorie-sleutel '{new_key}' bestaat al.")
    await db.pricing_categories.update_one({"id": cat_id}, {"$set": updates})
    # Cascade key rename to items referencing the old key
    if new_key and new_key != old_key:
        await db.pricing_items.update_many({"cat": old_key}, {"$set": {"cat": new_key}})
    doc = await db.pricing_categories.find_one({"id": cat_id}, {"_id": 0})
    await _log_activity(current.get("email"), "pricing_category.update", cat_id, {"fields": list(updates.keys())})
    return doc


@api_router.delete("/admin/pricing/categories/{cat_id}")
async def admin_delete_pricing_category(cat_id: str, cascade: bool = False, current=Depends(require_admin)):
    """Delete a category. By default refuses if any items still reference it —
    pass `cascade=true` to delete the category AND all its items in one shot."""
    doc = await db.pricing_categories.find_one({"id": cat_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Categorie niet gevonden.")
    key = doc.get("key")
    item_count = await db.pricing_items.count_documents({"cat": key})
    if item_count > 0 and not cascade:
        raise HTTPException(
            status_code=409,
            detail=f"Categorie '{key}' bevat nog {item_count} prijs-item(s). Verwijder eerst de items of gebruik ?cascade=true.",
        )
    if cascade and item_count > 0:
        await db.pricing_items.delete_many({"cat": key})
    await db.pricing_categories.delete_one({"id": cat_id})
    await _log_activity(current.get("email"), "pricing_category.delete", cat_id, {"key": key, "cascaded_items": item_count if cascade else 0})
    return {"ok": True, "cascaded_items": item_count if cascade else 0}


@api_router.get("/admin/pricing")
async def admin_list_pricing(current=Depends(require_admin)):
    items = await db.pricing_items.find({}, {"_id": 0}).to_list(1000)
    items.sort(key=lambda x: (x.get("service", ""), x.get("cat", ""), x.get("order", 100)))
    return items


@api_router.post("/admin/pricing", response_model=PricingItem)
async def admin_create_pricing(payload: PricingItemCreate, current=Depends(require_admin)):
    if payload.unit not in PRICING_UNIT_WHITELIST:
        raise HTTPException(status_code=400, detail=f"Unit '{payload.unit}' niet toegestaan.")
    if payload.max_price < payload.min_price:
        raise HTTPException(status_code=400, detail="max_price mag niet lager zijn dan min_price.")
    item = PricingItem(**payload.model_dump())
    doc = item.model_dump()
    doc["created_at"] = doc["created_at"].isoformat()
    await db.pricing_items.insert_one(doc)
    await _log_activity(current.get("email"), "pricing.create", item.id, {"nl": item.nl})
    return item


@api_router.patch("/admin/pricing/{item_id}")
async def admin_update_pricing(item_id: str, patch: PricingItemUpdate, current=Depends(require_admin)):
    updates = {k: v for k, v in patch.model_dump(exclude_unset=True).items() if v is not None}
    if "unit" in updates and updates["unit"] not in PRICING_UNIT_WHITELIST:
        raise HTTPException(status_code=400, detail=f"Unit '{updates['unit']}' niet toegestaan.")
    if not updates:
        raise HTTPException(status_code=400, detail="Geen wijzigingen aangeleverd.")
    if "min_price" in updates and "max_price" in updates and updates["max_price"] < updates["min_price"]:
        raise HTTPException(status_code=400, detail="max_price mag niet lager zijn dan min_price.")
    res = await db.pricing_items.update_one({"id": item_id}, {"$set": updates})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Prijs-item niet gevonden.")
    doc = await db.pricing_items.find_one({"id": item_id}, {"_id": 0})
    await _log_activity(current.get("email"), "pricing.update", item_id, {"fields": list(updates.keys())})
    return doc


@api_router.delete("/admin/pricing/{item_id}")
async def admin_delete_pricing(item_id: str, current=Depends(require_admin)):
    res = await db.pricing_items.delete_one({"id": item_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Prijs-item niet gevonden.")
    await _log_activity(current.get("email"), "pricing.delete", item_id)
    return {"ok": True}


app.include_router(api_router)
app.include_router(make_zoho_router(db))
app.include_router(make_stripe_router(db))
app.include_router(make_domain_router(db))
app.include_router(make_ai_provider_router(db))
app.include_router(make_peary_router(db, auth_dep=require_admin))
# Hero video uploads → mounted under /api/hero-videos. Uses the same
# require_admin JWT guard as the rest of the CMS. Public streaming route
# is intentionally unprotected so the marketing hero can render anonymously.
app.include_router(
    make_hero_uploads_router(db, require_admin),
    prefix="/api",
)

# Session middleware BEFORE CORS
SESSION_SECRET = os.environ.get('SESSION_SECRET', 'change-me-in-production-32-bytes-min')
app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET,
    session_cookie="pb_session",
    same_site="lax",
    https_only=False,
    max_age=60 * 60 * 8,  # 8 hours
)

# Client-sites (bv. SZ-beheerders-chat via Peary) mógen de API altijd bellen,
# onafhankelijk van de CORS_ORIGINS-env — anders blokkeert de browser de
# Peary-fetch uit szbarber.nl (geen access-control-allow-origin). Bij
# allow_credentials=True mag géén wildcard; deze lijst is expliciet.
_PEARY_FORCED_ORIGINS = [
    "https://szbarber.nl",
    "https://www.szbarber.nl",
    "https://sz-ladybarber.vercel.app",
]
_PB_CORS_ENV = [o.strip() for o in os.environ.get('CORS_ORIGINS', '*').split(',') if o.strip()]
if _PB_CORS_ENV == ['*']:
    _PB_CORS_ORIGINS = set(_PEARY_FORCED_ORIGINS)
else:
    _PB_CORS_ORIGINS = set(_PB_CORS_ENV) | set(_PEARY_FORCED_ORIGINS)
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=list(_PB_CORS_ORIGINS),
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger(__name__)


@app.on_event("startup")
async def on_startup():
    await seed_admin()
    await seed_portfolio()
    await seed_virus_scans()
    await seed_roadmap()
    await seed_pricing()
    # TTL index on ai_translate_hits — auto-expire rate-limit rows after 120s
    # (2× the 60s rolling window), keeps the collection bounded forever.
    try:
        await db.ai_translate_hits.create_index("created_at", expireAfterSeconds=120)
    except Exception as e:
        logger.warning(f"Could not create ai_translate_hits TTL index: {e}")
    # TTL index on advisory_locks — locks self-heal via `expires_at`, so a
    # crashed worker never leaves a stuck lock in the DB.
    try:
        await db.advisory_locks.create_index("expires_at", expireAfterSeconds=0)
    except Exception as e:
        logger.warning(f"Could not create advisory_locks TTL index: {e}")
    # Background poller for review invites (runs every ~15 min)
    asyncio.create_task(review_poller(db, _send_email))
    # Background poller for IMAP inbound tickets (runs every ~60s)
    asyncio.create_task(imap_poller(db, dec_secret))
    # Background poller: Zoho Books paid-invoice → review invite autopilot
    asyncio.create_task(_books_autopilot_loop())


async def seed_virus_scans():
    """One-shot: create 3 mock virus-scanner records so the CMS list can be reviewed.

    Real scanner integration (ClamAV, VirusTotal or Bitdefender GravityZone) is
    not wired yet — these mocks stay until credentials arrive.
    """
    try:
        existing = await db.virus_scans.count_documents({})
        if existing >= 3:
            return
        now = datetime.now(timezone.utc)
        mocks = [
            {
                "id": "mock-vs-1",
                "filename": "invoice_scan_2026Q1.zip",
                "path": "/uploads/mailbox/2026-02-08/invoice_scan_2026Q1.zip",
                "size_bytes": 452_320,
                "threat_name": "Trojan.Generic.KDZ.98123",
                "engine": "mock (bitdefender-simulator)",
                "severity": "high",
                "quarantined": True,
                "quarantined_at": (now - timedelta(hours=6)).isoformat(),
                "detected_at": (now - timedelta(hours=6)).isoformat(),
                "acknowledged": False,
                "source": "email-attachment",
                "note": "MOCKED — verbind een echte scanner om automatisch te scannen.",
            },
            {
                "id": "mock-vs-2",
                "filename": "cv-lucas.docm",
                "path": "/uploads/portal/1234/cv-lucas.docm",
                "size_bytes": 89_112,
                "threat_name": "Macro.Downloader.Agent",
                "engine": "mock (bitdefender-simulator)",
                "severity": "medium",
                "quarantined": True,
                "quarantined_at": (now - timedelta(hours=32)).isoformat(),
                "detected_at": (now - timedelta(hours=32)).isoformat(),
                "acknowledged": False,
                "source": "portal-upload",
                "note": "MOCKED — Word-macro met verdachte downloader.",
            },
            {
                "id": "mock-vs-3",
                "filename": "photo_lastminute.jpg.exe",
                "path": "/uploads/chat/session-84/photo_lastminute.jpg.exe",
                "size_bytes": 1_204_881,
                "threat_name": "PUA.DoubleExtension.Suspicious",
                "engine": "mock (heuristic)",
                "severity": "low",
                "quarantined": False,
                "restored_at": None,
                "detected_at": (now - timedelta(days=2)).isoformat(),
                "acknowledged": False,
                "source": "chatbot-upload",
                "note": "MOCKED — dubbele extensie, gebruiker geïnformeerd.",
            },
        ]
        for m in mocks:
            await db.virus_scans.update_one({"id": m["id"]}, {"$setOnInsert": m}, upsert=True)
        logger.info("virus_scans seeded (mocked)")
    except Exception as e:
        logger.warning(f"seed_virus_scans failed: {e}")


# Static seed content — case studies from /app/frontend/src/data/projects.js
_SEED_PORTFOLIO = [
    {"seed_id": "case-boekweit-cyber", "title": "Boekweit Logistics — Bitdefender Rollout", "category": "Cybersecurity", "tag": "Cybersecurity", "description": "Bitdefender GravityZone Elite uitgerold over 84 endpoints en 6 servers voor een noordelijk logistiek bedrijf. EDR, encryptie en 24/7 monitoring vanuit ons SOC. Storingen dalen met 74%, en het management krijgt maandelijkse risk-rapportages in duidelijke taal.", "image_url": "https://images.unsplash.com/photo-1550751827-4bd374c3f58b?crop=entropy&cs=srgb&fm=jpg&w=1400&q=85", "external_url": "https://www.pearblue.nl/services/computerbeveiliging/"},
    {"seed_id": "case-groninger-cloud", "title": "Groninger Zorgcoöperatie — Cloud Migratie", "category": "IT Infrastructuur", "tag": "IT Platform", "description": "Migratie van 32 werkplekken naar Nextcloud + Internxt met zero-downtime overgang. MFA, Zero-Trust device-compliance en herstelbare back-ups binnen 5 minuten.", "image_url": "https://images.unsplash.com/photo-1451187580459-43490279c0fa?crop=entropy&cs=srgb&fm=jpg&w=1200&q=85", "external_url": "https://www.pearblue.nl/services/it-infrastructuur/"},
    {"seed_id": "case-fresh-bakkerij", "title": "Bakkerij De Peer — Merkverhaal & Webshop", "category": "E-commerce", "tag": "E-commerce", "description": "Van huisstijl tot webshop met iDEAL en Mollie: een frisse online bakkerij die abonnementen op wekelijkse broodpakketten aanbiedt.", "image_url": "https://images.unsplash.com/photo-1509440159596-0249088772ff?crop=entropy&cs=srgb&fm=jpg&w=1200&q=85", "external_url": "https://www.pearblue.nl/diensten/"},
    {"seed_id": "case-aivoice", "title": "AiVoice Studio — AI Transcriptie SaaS", "category": "AI Product", "tag": "AI Product", "description": "Custom SaaS voor podcasters en journalisten: realtime transcriptie, samenvattingen en sprekerherkenning op Claude + Whisper. 400+ actieve creators, SLA 99,9%.", "image_url": "https://images.unsplash.com/photo-1590602847861-f357a9332bbc?crop=entropy&cs=srgb&fm=jpg&w=1200&q=85", "external_url": "https://www.pearblue.nl/services/kunstmatige-intelligentie-ai/"},
    {"seed_id": "case-fresh-studio", "title": "Fresh Studio — Creative Agency Site", "category": "Media Website", "tag": "Media Website", "description": "Portfoliosite voor een creatief bureau met vloeiende Framer Motion overgangen, headless CMS en meertalige content.", "image_url": "https://images.unsplash.com/photo-1519222970733-f546218fa6d7?crop=entropy&cs=srgb&fm=jpg&w=1200&q=85", "external_url": "https://www.pearblue.nl/portfolio/"},
    {"seed_id": "case-dashboards", "title": "Havenbedrijf — BI Dashboards", "category": "Analytics", "tag": "Analytics", "description": "Custom BI-dashboards voor havenoperaties met live KPI's uit meerdere bronsystemen. Opererende managers besparen 6 uur per week aan handmatige rapportage.", "image_url": "https://images.unsplash.com/photo-1551288049-bebda4e38f71?crop=entropy&cs=srgb&fm=jpg&w=1200&q=85", "external_url": "https://www.pearblue.nl/services/"},
]


async def seed_portfolio():
    """One-shot: import curated portfolio into db.projects if not already present."""
    try:
        for item in _SEED_PORTFOLIO:
            existing = await db.projects.find_one({"seed_id": item["seed_id"]})
            if existing:
                continue
            doc = {
                "id": str(uuid.uuid4()),
                "seed_id": item["seed_id"],
                "title": item["title"],
                "category": item["category"],
                "tag": item["tag"],
                "description": item["description"],
                "image_url": item["image_url"],
                "external_url": item.get("external_url"),
                "archived": False,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            await db.projects.insert_one(doc)
        logger.info("Seed portfolio ensured.")
    except Exception as e:
        logger.warning(f"Portfolio seed failed: {e}")


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
