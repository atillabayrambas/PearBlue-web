"""PearBlue AI-provider — exposeert OCR voor clients (zoals SZ Lady Barber).

PearBlue is de OpenRouter-provider: de OpenRouter-api-key staat ALLEEN hier
(op de PearBlue-zijde). Clients roepen /api/ai/ocr aan met hun eigen
service-token (X-PearService-Token in de header); PearBlue doet de OCR met
zijn eigen key en boekt de kosten op het Pear-credits-potje van die client.

Credits: 1 credit = 0,01 EUR (eurocent-ruilbaar). Gratis vision-modellen
(:free) kosten 0 credits; een betaald valback-model kost PEAR_CREDIT_COST.
De service-tokens en per-client potjes staan in Mongo (collectie pear_ai).

Client-env (per client):
  PEARBLUE_OCR_URL = https://<pearblue-backend>.onrender.com
  PEARBLUE_OCR_TOKEN = <het service-token van deze client>
"""
import os
import base64
import json
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, HTTPException, UploadFile, File, Header
from pydantic import BaseModel

OCR_KEY = os.environ.get("OPENROUTER_API_KEY", "")
OCR_FREE_MODEL = os.environ.get("OCR_FREE_MODEL", "nvidia/nemotron-3.5-super-vl:free")
OCR_PAID_MODEL = os.environ.get("OCR_PAID_MODEL", "google/gemini-omni-1.2-flash")
OCR_MODELS = [m.strip() for m in os.environ.get(
    "OCR_MODELS", f"{OCR_FREE_MODEL},{OCR_PAID_MODEL}").split(",") if m.strip()]

PEAR_CREDIT_ACTIVE = os.environ.get("PEAR_CREDIT_ACTIVE", "true").lower() in ("1", "true", "yes")
PEAR_CREDIT_COST = int(os.environ.get("PEAR_CREDIT_COST", "2"))  # credits per betaalde call


SYSTEM_PROMPT = (
    "Je deed een bon/factuur van een Nederlandse of EU-leverancier. Lees de "
    "tekst en beantwoord strikt in JSON, zonder extra tekst:\n"
    "{\n"
    '  "amount": <totaalbedrag als getal, alleen cijfers en punt, op 2 decimalen>,\n'
    '  "tax_rate": <btw-percentage: 21, 9, 6 of 0>,\n'
    '  "vendor": <leverancier/bedrijfsnaam>,\n'
    '  "description": <korte omschrijving van wat gekocht/gedaan is>,\n'
    '  "ref": <factuurnummer of bonnummer, of lege string>\n'
    "}\n"
    "Als iets niet te lezen is, gebruik lege string of 0. Gebruik de TOTAAL "
    "(incl. btw) van de bon als amount."
)


async def _pdf_first_page_png(raw: bytes) -> bytes | None:
    try:
        import io
        try:
            import pypdfium2 as pdfium  # type: ignore
            pdf = pdfium.PdfDocument(raw)
            bmp = pdf[0].render(scale=2.0)
            buf = io.BytesIO(); bmp.to_pil().save(buf, format="PNG")
            return buf.getvalue()
        except Exception:
            try:
                from pdf2image import convert_from_bytes  # type: ignore
                imgs = convert_from_bytes(raw, first_page=1, last_page=1)
                if imgs:
                    buf = io.BytesIO(); imgs[0].save(buf, format="PNG")
                    return buf.getvalue()
            except Exception:
                return None
    except Exception:
        return None


async def _pdf_text(raw: bytes) -> str:
    """Tekstlaag van een PDF halen (pypdf) — fallback voor digitale PDF's die
    geen image-conversie nodig hebben en voor als pypdfium2 ontbreekt."""
    try:
        import io
        from pypdf import PdfReader  # type: ignore
        r = PdfReader(io.BytesIO(raw))
        txt = "\n".join((pg.extract_text() or "") for pg in r.pages[:5])
        return txt.strip()
    except Exception:
        return ""


async def _call_model(content: list, model: str) -> dict:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": content + [
                {"type": "text", "text": "Lees deze bon/factuur en geef de gevraagde JSON."}]},
        ],
        "temperature": 0,
    }
    try:
        async with httpx.AsyncClient(timeout=120) as c:
            r = await c.post("https://openrouter.ai/api/v1/chat/completions",
                             headers={"Authorization": f"Bearer {OCR_KEY}",
                                      "Content-Type": "application/json"},
                             json=payload)
    except Exception as e:
        return {"ok": False, "reason": f"OCR-aanroep mislukt: {str(e)[:100]}"}
    if r.status_code != 200:
        return {"ok": False, "reason": f"OCR-service fout (HTTP {r.status_code})."}
    try:
        msg = r.json()["choices"][0]["message"]["content"]
    except Exception:
        return {"ok": False, "reason": "OCR-gaf geen bruikbaar antwoord."}
    cleaned = msg.strip()
    if "```json" in cleaned:
        cleaned = cleaned.split("```json", 1)[1].split("```", 1)[0].strip()
    elif "```" in cleaned:
        p = cleaned.split("```"); cleaned = p[1] if len(p) > 1 else cleaned
    try:
        data = json.loads(cleaned)
    except Exception:
        try:
            s = cleaned.find("{"); e = cleaned.rfind("}")
            data = json.loads(cleaned[s:e + 1])
        except Exception:
            return {"ok": False, "reason": f"OCR kon de bon niet parsen: {msg[:120]}"}
    try:
        amount = round(float(str(data.get("amount") or 0).replace(",", ".").replace("€", "").strip()), 2)
    except Exception:
        amount = 0.0
    tax = data.get("tax_rate")
    try:
        tax = int(float(tax)) if tax is not None else 21
    except Exception:
        tax = 21
    if tax not in (0, 6, 9, 21):
        tax = 21
    vendor = str(data.get("vendor") or "").strip()
    # STRENG: als een verplicht veld ontbreekt, geef een fout i.p.v. akkoord
    # met een leeg bedrag — anders boekt de gebruiker een bon zonder bedrag.
    if amount <= 0:
        return {"ok": False,
                "reason": "Het bedrag is niet uitgelezen. Controleer of het totaalbedrag duidelijk leesbaar is op de bon."}
    if not vendor:
        return {"ok": False,
                "reason": "De leverancier is niet uitgelezen. Zorg dat de bedrijfsnaam goed leesbaar is op de bon."}
    return {
        "ok": True, "amount": amount, "tax_rate": tax,
        "vendor": vendor,
        "description": str(data.get("description") or "").strip(),
        "ref": str(data.get("ref") or "").strip(), "model": model,
    }


def make_router(db):
    router = APIRouter(prefix="/api/ai", tags=["ai-provider"])

    async def _resolve_client(service_token: str) -> str | None:
        if not service_token:
            return None
        doc = await db.pear_ai_clients.find_one({"service_token": service_token})
        return doc.get("client") if doc else None

    @router.post("/ocr")
    async def ai_ocr(
        file: UploadFile = File(...),
        x_pear_service_token: str = Header(default=""),
    ):
        if not OCR_KEY:
            raise HTTPException(503, "PearBlue AI-provider niet geconfigureerd (OPENROUTER_API_KEY ontbreekt).")
        client = await _resolve_client(x_pear_service_token)
        if not client:
            raise HTTPException(401, "Ongeldig service-token.")
        allowed = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}
        fn = file.filename or ""
        if not any(fn.lower().endswith(e) for e in allowed):
            raise HTTPException(400, "Alleen foto (jpg/png) of pdf.")
        raw = await file.read()
        if len(raw) > 8 * 1024 * 1024:
            raise HTTPException(413, "Bestand te groot (max 8 MB).")

        fn_l = fn.lower()
        payload_b64 = None; mime = ""
        pdf_text = ""
        if fn_l.endswith((".jpg", ".jpeg", ".png", ".webp")):
            mime = "image/png" if fn_l.endswith((".png", ".webp")) else "image/jpeg"
            payload_b64 = base64.b64encode(raw).decode()
        elif fn_l.endswith(".pdf"):
            png = await _pdf_first_page_png(raw)
            if png:
                mime = "image/png"; payload_b64 = base64.b64encode(png).decode()
            else:
                pdf_text = await _pdf_text(raw)  # digitale PDF zonder image-conversie
        if payload_b64:
            content = [{"type": "image_url", "image_url": {"url": f"data:{mime};base64,{payload_b64}"}}]
        elif pdf_text:
            content = [{"type": "text", "text": f"Bon/invoice-tekst:\n{pdf_text[:6000]}"}]
        else:
            return {"ok": False, "reason": "Kon geen afbeelding of leesbare tekst uit dit bestand halen."}

        result = None
        for model in OCR_MODELS:
            res = await _call_model(content, model)
            if res.get("ok"):
                res["used_free"] = str(model).endswith(":free")
                res["credit_cost"] = 0 if res["used_free"] else PEAR_CREDIT_COST
                result = res
                break
        if not result:
            return {"ok": False, "reason": "Geen OCR-model werkte."}

        # Pear-credits afschrijven (alleen bij betaalde call)
        credits_used = result.get("credit_cost", 0)
        credits_left = None
        if PEAR_CREDIT_ACTIVE and credits_used > 0:
            upd = await db.pear_ai_credits.update_one(
                {"client": client},
                {"$inc": {"balance": -credits_used},
                 "$push": {"history": {"at": datetime.now(timezone.utc).isoformat(),
                                       "cost": credits_used, "model": result["model"]}}},
                upsert=True,
            )
            doc = await db.pear_ai_credits.find_one({"client": client})
            credits_left = (doc or {}).get("balance", 0)
        result["client"] = client
        result["credits_used"] = credits_used
        result["credits_left"] = credits_left
        return result

    @router.get("/credits")
    async def ai_credits(x_pear_service_token: str = Header(default=""), detail: str = "0"):
        """Pear-credits-potje van deze client. detail=1 geeft de volledige
        historie (gebruik + bijvullingen) voor de credits-pagina."""
        client = await _resolve_client(x_pear_service_token)
        if not client:
            raise HTTPException(401, "Ongeldig service-token.")
        doc = await db.pear_ai_credits.find_one({"client": client})
        history = (doc or {}).get("history", [])
        out = {"client": client,
               "balance": (doc or {}).get("balance", 0),
               "unit": "1 credit = 1 cent",
               "history_count": len(history)}
        if detail == "1":
            out["history"] = history[-200:]  # laatste 200 gebeurtenissen
        return out

    @router.post("/credits/topup")
    async def ai_credits_topup(
        x_pear_service_token: str = Header(default=""),
        body: dict | None = None,
    ):
        """Bijvullen van het potje (markering 'opgeladen via PearBlue').
        In productie koppel je hier een PearBlue-betaalstap; voor nu logt hij
        de bijvulling in de historie zodat de credits-pagina hem toont."""
        client = await _resolve_client(x_pear_service_token)
        if not client:
            raise HTTPException(401, "Ongeldig service-token.")
        body = body or {}
        try:
            amount = int(body.get("amount", 0))
        except Exception:
            amount = 0
        if amount <= 0:
            raise HTTPException(400, "Bedrag moet > 0 zijn (in credits).")
        now = datetime.now(timezone.utc).isoformat()
        await db.pear_ai_credits.update_one(
            {"client": client},
            {"$inc": {"balance": amount},
             "$push": {"history": {"at": now, "kind": "topup",
                                   "amount": amount, "note": "Opgeladen via PearBlue"}}},
            upsert=True,
        )
        doc = await db.pear_ai_credits.find_one({"client": client})
        return {"ok": True, "balance": (doc or {}).get("balance", 0),
                "topup": {"at": now, "amount": amount}}

    return router