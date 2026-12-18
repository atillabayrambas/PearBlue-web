"""Self-service domain checker & order for PearBlue — Strato-style.

Live availability via registry RDAP (no account needed). Checkout via the same
Stripe pattern as hosting. Registration is executed by Atilla (or a registrar
reseller API once one is wired) right after payment — see `registrar_ready`.
"""
import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone

import stripe
from fastapi import APIRouter, HTTPException, Request

STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY", "").strip()
FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:3000")

stripe.api_key = STRIPE_SECRET_KEY


def _cent(euro: float) -> int:
    return int(round(euro * 100))


# Retail price per year per TLD (EUR, INCL. 21% VAT) — consumer-facing, undercuts
# Strato (e.g. .nl €7,20). Wholesale basis (Nov 2026): .nl SIDN €4,38 excl btw /
# Openprovider Member cost-price (~€4,50–5,10 incl); .com ~€12,45 incl, .net ~€13,20,
# .org ~€12,45, .eu ~€5,80, .de ~€4,60, .be ~€6,90, .io ~€46. Margin ~20–30% on top.
# registrar_ready=False until a registrar reseller API is wired for auto-registration.
DOMAIN_PRICES = {
    "nl": 6.95, "de": 6.95, "eu": 7.95, "be": 8.95,
    "com": 14.95, "org": 14.95, "net": 15.95, "io": 55.00,
}
DOMAIN_ORDER = ["nl", "com", "net", "be", "eu", "org", "de", "io"]
REGISTRAR_READY = False

# OpenProvider reseller API credentials (from Render env). Login returns a 48h
# bearer token; we cache it per cold start. Availability is checked against the
# real registry via /v1/domains/check; RDAP remains the fallback.
OPR_BASE = os.environ.get("OPR_API_BASE", "https://api.openprovider.eu/v1")
OPR_USERNAME = os.environ.get("OPR_USERNAME", "").strip()
OPR_PASSWORD = os.environ.get("OPR_PASSWORD", "").strip()
_opr_token_cache = {"tok": None}


def _opr_token():
    if _opr_token_cache["tok"]:
        return _opr_token_cache["tok"]
    if not (OPR_USERNAME and OPR_PASSWORD):
        return None
    body = json.dumps({"username": OPR_USERNAME, "password": OPR_PASSWORD}).encode()
    req = urllib.request.Request(f"{OPR_BASE}/auth/login", data=body,
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            d = json.loads(r.read().decode())
            if d.get("code") == 0:
                _opr_token_cache["tok"] = d["data"]["token"]
    except Exception:
        return None
    return _opr_token_cache["tok"]


def _opr_available(name: str, tld: str):
    """True = available (free), False = taken, None = unknown/API error."""
    tok = _opr_token()
    if not tok:
        return None
    body = json.dumps({"domains": [{"name": name, "extension": tld}]}).encode()
    req = urllib.request.Request(f"{OPR_BASE}/domains/check", data=body,
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {tok}"},
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            d = json.loads(r.read().decode())
            if d.get("code") == 0:
                res = (d.get("data") or {}).get("results") or []
                for x in res:
                    if x.get("domain") == f"{name}.{tld}":
                        s = x.get("status")
                        if s == "free":
                            return True
                        if s == "taken":
                            return False
    except Exception:
        return None
    return None


def _rdap_available(name: str, tld: str):
    """True = taken, False = available, None = unknown."""
    fqdn = f"{name}.{tld}"
    url = f"https://rdap.org/domain/{fqdn}"
    try:
        with urllib.request.urlopen(url, timeout=12) as r:
            return 200 <= r.status < 300
    except urllib.error.HTTPError as e:
        return False if e.code == 404 else None
    except Exception:
        return None


def make_domain_router(db) -> APIRouter:
    router = APIRouter(prefix="/api")

    def _monthly_amount_cents(tld: str) -> int:
        # Monthly incasso = annual retail / 12 (same margin, spread). Min €0,50.
        return max(50, round(DOMAIN_PRICES[tld] * 100 / 12))

    async def _get_recurring_price(tld: str) -> str:
        rec = await db.dom_sub_prices.find_one({"tld": tld})
        if rec:
            return rec["price_id"]
        prod = stripe.Product.create(name="PearBlue — domein abonnement (maandelijkse incasso)")
        price = stripe.Price.create(
            currency="eur",
            unit_amount=_monthly_amount_cents(tld),
            recurring={"interval": "month"},
            product=prod.id,
            nickname=f".{tld} — maandelijkse incasso",
        )
        await db.dom_sub_prices.update_one({"tld": tld}, {"$set": {"price_id": price.id}}, upsert=True)
        return price.id

    @router.post("/domains/check")
    async def domains_check(request: Request):
        try:
            body = json.loads(await request.body())
        except Exception:
            raise HTTPException(422, "Invalid body")
        name = str(body.get("name") or "").strip().lower()
        if not name or len(name) < 2 or len(name) > 63:
            raise HTTPException(422, "Voer een geldige domeinnaam in (2–63 tekens)")
        if not all(c.isalnum() or c == "-" for c in name):
            raise HTTPException(422, "Alleen letters, cijfers en koppeltekens")
        opr_active = bool(_opr_token())
        results = []
        for tld in DOMAIN_ORDER:
            if not DOMAIN_PRICES.get(tld):
                continue
            avail = _opr_available(name, tld) if opr_active else None
            if avail is None:
                rdap = _rdap_available(name, tld)
                avail = (rdap is False) if rdap is not None else None
            results.append({
                "tld": tld,
                "domain": f"{name}.{tld}",
                "available": avail is True,
                "taken": avail is False,
                "unknown": avail is None,
                "price_year_cents": _cent(DOMAIN_PRICES[tld]),
                "price_year_eur": DOMAIN_PRICES[tld],
                "source": "openprovider" if (opr_active and avail is not None) else "rdap",
            })
        return {"results": results, "registrar_ready": REGISTRAR_READY}

    @router.post("/domains/checkout")
    async def domains_checkout(request: Request):
        if not STRIPE_SECRET_KEY:
            raise HTTPException(503, "Stripe not configured")
        try:
            body = json.loads(await request.body())
        except Exception:
            raise HTTPException(422, "Invalid body")
        name = str(body.get("domain") or "").strip().lower()
        years = int(body.get("years") or 1)
        if years not in (1, 2, 5):
            raise HTTPException(422, "Kies een registratietermijn via ons scherm")
        # Parse the TLD from the full domain (client is not the source of truth).
        fqdn = name
        tld = next((t for t in DOMAIN_ORDER if fqdn.endswith(f".{t}")), None)
        if not tld or tld not in DOMAIN_PRICES:
            raise HTTPException(400, "Unknown TLD")
        name = fqdn[: -(len(tld) + 1)]
        if not (2 <= len(name) <= 63) or not all(c.isalnum() or c == "-" for c in name):
            raise HTTPException(422, "Ongeldige domeinnaam")
        amount = _cent(DOMAIN_PRICES[tld]) * years
        period = f"{years} jaar" if years != 1 else "1 jaar"
        try:
            session = stripe.checkout.Session.create(
                mode="payment",
                payment_method_types=["ideal", "card"],
                line_items=[{
                    "price_data": {
                        "currency": "eur",
                        "product_data": {"name": f"PearBlue — domein {fqdn} ({period})"},
                        "unit_amount": amount,
                    },
                    "quantity": 1,
                }],
                success_url=f"{FRONTEND_URL}/domeinen?payment=succes&session_id={{CHECKOUT_SESSION_ID}}",
                cancel_url=f"{FRONTEND_URL}/domeinen?payment=geannuleerd",
                metadata={"domain": fqdn, "tld": tld, "years": str(years), "type": "domain"},
            )
        except stripe.error.StripeError as e:
            raise HTTPException(500, f"Stripe checkout failed: {e.user_message or str(e)}")
        await db.domain_orders.insert_one({
            "session_id": session.id,
            "domain": fqdn,
            "tld": tld,
            "years": years,
            "amount_cents": amount,
            "currency": "eur",
            "status": "initiated",
            "payment_status": "pending",
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        })
        return {"checkout_url": session.url, "session_id": session.id}

    @router.post("/domains/subscribe")
    async def domains_subscribe(request: Request):
        """Monthly incasso for a domain. Atilla pays the registry yearly; the client
        signs a recurring SEPA direct-debit mandate and is charged monthly."""
        if not STRIPE_SECRET_KEY:
            raise HTTPException(503, "Stripe not configured")
        try:
            body = json.loads(await request.body())
        except Exception:
            raise HTTPException(422, "Invalid body")
        fqdn = str(body.get("domain") or "").strip().lower()
        tld = next((t for t in DOMAIN_ORDER if fqdn.endswith(f".{t}")), None)
        if not tld or tld not in DOMAIN_PRICES:
            raise HTTPException(400, "Unknown TLD")
        name = fqdn[: -(len(tld) + 1)]
        if not (2 <= len(name) <= 63) or not all(c.isalnum() or c == "-" for c in name):
            raise HTTPException(422, "Ongeldige domeinnaam")
        try:
            price_id = await _get_recurring_price(tld)
            session = stripe.checkout.Session.create(
                mode="subscription",
                payment_method_types=["sepa_debit", "card"],
                line_items=[{"price": price_id, "quantity": 1}],
                subscription_data={"metadata": {"domain": fqdn, "tld": tld, "type": "domain_sub"}},
                success_url=f"{FRONTEND_URL}/domeinen?payment=succes&session_id={{CHECKOUT_SESSION_ID}}",
                cancel_url=f"{FRONTEND_URL}/domeinen?payment=geannuleerd",
                locale="nl",
                metadata={"domain": fqdn, "tld": tld, "type": "domain_sub"},
            )
        except stripe.error.StripeError as e:
            raise HTTPException(500, f"Stripe subscribe failed: {e.user_message or str(e)}")
        await db.domain_subs.insert_one({
            "session_id": session.id,
            "domain": fqdn,
            "tld": tld,
            "monthly_cents": _monthly_amount_cents(tld),
            "currency": "eur",
            "status": "initiated",
            "payment_status": "pending",
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        })
        return {"checkout_url": session.url, "session_id": session.id}

    @router.get("/domains/status/{session_id}")
    async def domains_status(session_id: str):
        record = await db.domain_orders.find_one({"session_id": session_id}, {"_id": 0})
        if not record:
            raise HTTPException(404, "Order not found")
        if record.get("payment_status") != "paid":
            try:
                s = stripe.checkout.Session.retrieve(session_id)
                if s.payment_status == "paid" or s.status == "complete":
                    await db.domain_orders.update_one(
                        {"session_id": session_id, "payment_status": {"$ne": "paid"}},
                        {"$set": {"status": "completed", "payment_status": "paid",
                                  "updated_at": datetime.now(timezone.utc)}},
                    )
            except stripe.error.StripeError:
                pass
        record = await db.domain_orders.find_one({"session_id": session_id}, {"_id": 0})
        return {
            "session_id": record["session_id"],
            "domain": record.get("domain"),
            "tld": record.get("tld"),
            "years": record.get("years"),
            "status": record.get("status"),
            "payment_status": record.get("payment_status"),
            "amount_cents": record.get("amount_cents"),
        }

    return router