"""FastAPI backend for Uzhavan Link — AI-Powered Voice-First Agricultural Operating System (AgriOS)."""

from __future__ import annotations

import json
import logging
import random
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import ai_engine
import routes_v2
import services
from database import get_connection, init_db
from security import rate_limiter, sanitize_text

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Uzhavan Link AgriOS API",
    description="Voice-First AI Agricultural Operating System Backend",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    if request.url.path.startswith("/api/"):
        rate_limiter.check(request)
    try:
        return await call_next(request)
    except Exception as exc:
        routes_v2.record_error(request.url.path, request.method, type(exc).__name__, str(exc))
        raise


app.include_router(routes_v2.router)
app.mount("/uploads", StaticFiles(directory=routes_v2.UPLOAD_DIR), name="uploads")


class VoiceParseRequest(BaseModel):
    transcript: str
    language: str = "Tamil"
    default_district: str = "Coimbatore"


class ListingCreateRequest(BaseModel):
    farmer_id: int
    crop: str
    variety: str = "Local Fresh"
    quantity_kg: float
    grade: str = "A"
    asking_price: float
    district: str
    channel: str = "app"
    language: str = "Tamil"
    voice_transcript: str | None = None


class NegotiationRequest(BaseModel):
    crop: str
    grade: str = "A"
    offered_price: float
    distance_km: float = 25.0
    quantity_kg: float = 250.0


class ProcurementMatchRequest(BaseModel):
    crop: str
    target_qty_kg: float
    buyer_id: int = 1
    min_grade: str = "B"


class OrderCreateRequest(BaseModel):
    buyer_id: int = 1
    crop: str
    agreed_price_per_kg: float
    items: list[dict[str, Any]]
    transport_km: float = 28.0


class ProactiveCallRequest(BaseModel):
    farmer_id: int
    trigger_type: str = "PRICE_SPIKE"
    language: str = "Tamil"
    custom_note: str | None = None


class CompanionChatRequest(BaseModel):
    message: str
    language: str = "Tamil"


class IVRTurnRequest(BaseModel):
    dtmf: str | None = None
    spoken_text: str | None = None
    language: str = "Tamil"
    farmer_id: int = 1


class VoiceSymptomRequest(BaseModel):
    symptoms_text: str
    crop: str = "Tomato"
    language: str = "Tamil"


class SchemeCheckRequest(BaseModel):
    land_acres: float
    has_irrigation: bool = True
    crop: str = "Tomato"
    trust_score: int = 95


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "Uzhavan Link AgriOS"}


@app.get("/api/overview")
def get_overview() -> dict[str, Any]:
    conn = get_connection()
    farmers = conn.execute("SELECT COUNT(*) as c, AVG(trust_score) as avg_ts FROM farmers").fetchone()
    listings = conn.execute("SELECT COUNT(*) as c, COALESCE(SUM(remaining_kg), 0) as kg FROM listings WHERE status = 'ACTIVE'").fetchone()
    orders = conn.execute("SELECT COUNT(*) as c, COALESCE(SUM(total_amount), 0) as gmv FROM orders").fetchone()
    calls = conn.execute("SELECT COUNT(*) as c FROM proactive_calls").fetchone()
    recent_calls = [dict(r) for r in conn.execute(
        """
        SELECT pc.*, f.name as farmer_name, f.district, f.phone_type
        FROM proactive_calls pc JOIN farmers f ON pc.farmer_id = f.id
        ORDER BY pc.id DESC LIMIT 5
        """
    ).fetchall()]
    conn.close()
    return {
        "metrics": {
            "active_farmers": farmers["c"],
            "avg_trust_score": round(farmers["avg_ts"] or 0, 1),
            "active_listings": listings["c"],
            "available_supply_kg": round(listings["kg"], 1),
            "escrow_orders": orders["c"],
            "total_gmv_inr": round(orders["gmv"], 0),
            "proactive_calls_dispatched": calls["c"],
            "languages_supported": len(ai_engine.SUPPORTED_LANGUAGES),
        },
        "recent_proactive_calls": recent_calls,
        "languages": ai_engine.SUPPORTED_LANGUAGES,
    }


@app.get("/api/farmers")
def list_farmers() -> list[dict[str, Any]]:
    conn = get_connection()
    rows = conn.execute("SELECT * FROM farmers ORDER BY trust_score DESC").fetchall()
    conn.close()
    res = []
    for r in rows:
        d = dict(r)
        d["seasonal_yields"] = json.loads(d.pop("seasonal_yields_json"))
        d["crop_history"] = json.loads(d.pop("crop_history_json"))
        res.append(d)
    return res


@app.get("/api/buyers")
def list_buyers() -> list[dict[str, Any]]:
    conn = get_connection()
    rows = [dict(r) for r in conn.execute("SELECT * FROM buyers").fetchall()]
    conn.close()
    return rows


@app.get("/api/listings")
def list_listings() -> list[dict[str, Any]]:
    conn = get_connection()
    rows = [dict(r) for r in conn.execute(
        """
        SELECT l.*, f.name as farmer_name, f.village, f.trust_score, f.trust_tier,
               f.phone_type, f.lat, f.lng
        FROM listings l
        JOIN farmers f ON l.farmer_id = f.id
        WHERE l.status = 'ACTIVE' AND l.remaining_kg > 0
        ORDER BY l.id DESC
        """
    ).fetchall()]
    conn.close()
    return rows


@app.post("/api/voice/parse-listing")
def parse_voice_listing(req: VoiceParseRequest) -> dict[str, Any]:
    return ai_engine.parse_voice_to_listing(req.transcript, req.language, req.default_district)


@app.post("/api/listings")
def create_listing(req: ListingCreateRequest) -> dict[str, Any]:
    mn, md, mx = ai_engine.get_crop_benchmark(req.crop)
    grade_mult = {"A": 1.04, "B": 0.96, "C": 0.85}.get(req.grade, 1.0)
    now_str = datetime.now().isoformat(timespec="seconds")
    today_str = datetime.now().strftime("%Y-%m-%d")

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO listings (
            farmer_id, crop, variety, quantity_kg, remaining_kg, grade,
            asking_price, fair_price_min, fair_price_modal, fair_price_max,
            district, harvest_date, channel, language, voice_transcript, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', ?)
        """,
        (
            req.farmer_id, req.crop, req.variety, req.quantity_kg, req.quantity_kg,
            req.grade, req.asking_price, round(mn * grade_mult, 1),
            round(md * grade_mult, 1), round(mx * grade_mult, 1),
            req.district, today_str, req.channel, req.language, req.voice_transcript, now_str,
        ),
    )
    new_id = cur.lastrowid
    conn.commit()
    row = dict(cur.execute(
        """
        SELECT l.*, f.name as farmer_name, f.village, f.trust_score, f.trust_tier, f.phone_type
        FROM listings l JOIN farmers f ON l.farmer_id = f.id WHERE l.id = ?
        """,
        (new_id,),
    ).fetchone())
    conn.close()
    return row


@app.post("/api/negotiation/evaluate")
def evaluate_negotiation(req: NegotiationRequest) -> dict[str, Any]:
    return ai_engine.evaluate_negotiation(
        crop=req.crop,
        grade=req.grade,
        offered_price=req.offered_price,
        distance_km=req.distance_km,
        quantity_kg=req.quantity_kg,
    )


@app.post("/api/procurement/match")
def match_procurement(req: ProcurementMatchRequest) -> dict[str, Any]:
    conn = get_connection()
    buyer = conn.execute("SELECT * FROM buyers WHERE id = ?", (req.buyer_id,)).fetchone()
    conn.close()
    if not buyer:
        raise HTTPException(status_code=404, detail="Buyer not found")
    return ai_engine.aggregate_procurement(
        crop=req.crop,
        target_qty_kg=req.target_qty_kg,
        buyer_lat=buyer["lat"],
        buyer_lng=buyer["lng"],
        min_grade=req.min_grade,
    )


@app.get("/api/orders")
def list_orders() -> list[dict[str, Any]]:
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT o.*, b.name as buyer_name, b.category as buyer_category, b.district as buyer_district
        FROM orders o JOIN buyers b ON o.buyer_id = b.id
        ORDER BY o.id DESC
        """
    ).fetchall()
    conn.close()
    res = []
    for r in rows:
        d = dict(r)
        d["items"] = json.loads(d.pop("items_json"))
        res.append(d)
    return res


@app.post("/api/orders")
def create_order(req: OrderCreateRequest) -> dict[str, Any]:
    if not req.items:
        raise HTTPException(status_code=400, detail="Order must include at least one farm allocation.")
    total_qty = sum(float(i.get("allocated_kg", i.get("qty_kg", 0))) for i in req.items)
    if total_qty <= 0:
        raise HTTPException(status_code=400, detail="Total quantity must be positive.")

    total_amount = round(total_qty * req.agreed_price_per_kg, 2)
    batch_code = f"UZL-2026-{random.randint(1000, 9999)}"
    now_str = datetime.now().isoformat(timespec="seconds")

    conn = get_connection()
    cur = conn.cursor()
    normalized_items = []
    for item in req.items:
        qty = float(item.get("allocated_kg", item.get("qty_kg", 0)))
        lid = item.get("listing_id")
        if lid:
            cur.execute(
                "UPDATE listings SET remaining_kg = MAX(0, remaining_kg - ?) WHERE id = ?",
                (qty, lid),
            )
            cur.execute(
                "UPDATE listings SET status = 'FULFILLED' WHERE id = ? AND remaining_kg <= 0.1",
                (lid,),
            )
        normalized_items.append({
            "farmer_id": item.get("farmer_id"),
            "farmer_name": item.get("farmer_name"),
            "district": item.get("district"),
            "qty_kg": qty,
            "trust_score": item.get("trust_score", 95),
        })

    cur.execute(
        """
        INSERT INTO orders (
            batch_code, buyer_id, crop, total_quantity_kg, agreed_price_per_kg,
            total_amount, escrow_status, is_aggregated, items_json, transport_km, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, 'ESCROW_FUNDED', ?, ?, ?, ?)
        """,
        (
            batch_code, req.buyer_id, req.crop, round(total_qty, 1), req.agreed_price_per_kg,
            total_amount, 1 if len(normalized_items) > 1 else 0,
            json.dumps(normalized_items), req.transport_km, now_str,
        ),
    )
    order_id = cur.lastrowid
    tx_ref = f"TXN-UZL-{random.randint(10000, 99999)}"
    cur.execute(
        "INSERT INTO payments (order_id, batch_code, buyer_id, amount, method, status, transaction_ref, created_at) VALUES (?, ?, ?, ?, 'UPI_ESCROW', 'ESCROW_LOCKED', ?, ?)",
        (order_id, batch_code, req.buyer_id, total_amount, tx_ref, now_str),
    )
    cur.execute(
        "INSERT INTO notifications (user_id, category, title, body, is_read, created_at) VALUES (1, 'ORDER', ?, ?, 0, ?)",
        (f"New Escrow Order {batch_code}", f"{req.crop} ({round(total_qty, 1)} kg) · ₹{total_amount:,.0f} locked in Escrow.", now_str),
    )
    conn.commit()
    row = dict(cur.execute(
        """
        SELECT o.*, b.name as buyer_name, b.category as buyer_category, b.district as buyer_district
        FROM orders o JOIN buyers b ON o.buyer_id = b.id WHERE o.id = ?
        """,
        (order_id,),
    ).fetchone())
    conn.close()
    row["items"] = json.loads(row.pop("items_json"))
    return row


@app.post("/api/orders/{order_id}/advance-escrow")
def advance_escrow(order_id: int) -> dict[str, Any]:
    stages = ["ESCROW_FUNDED", "INSPECTION_PASSED", "IN_TRANSIT", "DELIVERED", "UPI_RELEASED"]
    conn = get_connection()
    row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Order not found")
    cur_idx = stages.index(row["escrow_status"]) if row["escrow_status"] in stages else 0
    next_stage = stages[min(len(stages) - 1, cur_idx + 1)]
    pay_status = "RELEASED" if next_stage == "UPI_RELEASED" else "ESCROW_LOCKED"
    conn.execute("UPDATE orders SET escrow_status = ?, payment_status = ? WHERE id = ?", (next_stage, pay_status, order_id))
    conn.execute("UPDATE payments SET status = ? WHERE order_id = ?", (pay_status, order_id))
    conn.commit()
    updated = dict(conn.execute(
        """
        SELECT o.*, b.name as buyer_name, b.category as buyer_category, b.district as buyer_district
        FROM orders o JOIN buyers b ON o.buyer_id = b.id WHERE o.id = ?
        """,
        (order_id,),
    ).fetchone())
    conn.close()
    updated["items"] = json.loads(updated.pop("items_json"))
    return updated


@app.get("/api/trace/{batch_code}")
def trace_batch(batch_code: str) -> dict[str, Any]:
    conn = get_connection()
    row = conn.execute(
        """
        SELECT o.*, b.name as buyer_name, b.category as buyer_category, b.district as buyer_district
        FROM orders o JOIN buyers b ON o.buyer_id = b.id WHERE o.batch_code = ?
        """,
        (batch_code,),
    ).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Batch QR code not found")
    d = dict(row)
    d["items"] = json.loads(d.pop("items_json"))
    return d


@app.get("/api/proactive/calls")
def list_proactive_calls() -> list[dict[str, Any]]:
    conn = get_connection()
    rows = [dict(r) for r in conn.execute(
        """
        SELECT pc.*, f.name as farmer_name, f.district, f.phone, f.phone_type
        FROM proactive_calls pc JOIN farmers f ON pc.farmer_id = f.id
        ORDER BY pc.id DESC
        """
    ).fetchall()]
    conn.close()
    return rows


@app.post("/api/proactive/trigger")
def trigger_proactive_call(req: ProactiveCallRequest) -> dict[str, Any]:
    conn = get_connection()
    farmer = conn.execute("SELECT * FROM farmers WHERE id = ?", (req.farmer_id,)).fetchone()
    if not farmer:
        conn.close()
        raise HTTPException(status_code=404, detail="Farmer not found")

    lang = req.language or farmer["preferred_language"]
    templates = {
        "WEATHER_ALERT": (
            f"Heavy Rain Alert for {farmer['district']}",
            f"வணக்கம் {farmer['name']}! அடுத்த 24 மணி நேரத்தில் {farmer['district']} பகுதியில் கனமழை பெய்ய வாய்ப்புள்ளது. பழுத்த பயிர்களை உடனே அறுவடை செய்யவும்.",
            f"Hello {farmer['name']}! Heavy rain expected in {farmer['district']} within 24 hours. Harvest ripe crops today to prevent spoilage.",
            "Farmer pressed 1: Requested express transport pickup",
        ),
        "PRICE_SPIKE": (
            f"Mandi Price Surge (+16%) near {farmer['district']}",
            f"வணக்கம் {farmer['name']}! சென்னை & கோவை மண்டிகளில் தக்காளி விலை ₹27/கிலோ வரை உயர்ந்துள்ளது. உடனே பட்டியலிட 1 அழுத்தவும்.",
            f"Hello {farmer['name']}! Tomato prices surged +16% to ₹27/kg in nearby mandis. Press 1 to list your harvest now.",
            "Farmer pressed 1: Voice listing initiated",
        ),
        "BUYER_DEMAND": (
            f"Bulk Buyer Match (14 km from {farmer['village']})",
            f"வணக்கம் {farmer['name']}! 14 கி.மீ தொலைவில் உள்ள ஹோட்டல் கிச்சன் 400 கிலோ விளைபொருள் கோரியுள்ளது. உடனே இணைய 1 அழுத்தவும்.",
            f"Hello {farmer['name']}! A verified bulk buyer 14 km from {farmer['village']} needs 400 kg produce. Press 1 to join order.",
            "Farmer joined Smart Order Aggregation pool",
        ),
    }
    title, msg_ta, msg_en, action = templates.get(req.trigger_type, templates["PRICE_SPIKE"])
    if req.custom_note:
        msg_en = f"{msg_en} ({req.custom_note})"
    msg_native = msg_ta if lang == "Tamil" else msg_en
    now_str = datetime.now().isoformat(timespec="seconds")

    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO proactive_calls (
            farmer_id, trigger_type, language, title, message_native,
            message_en, status, farmer_action, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, 'COMPLETED', ?, ?)
        """,
        (farmer["id"], req.trigger_type, lang, title, msg_native, msg_en, action, now_str),
    )
    cid = cur.lastrowid
    conn.commit()
    created = dict(cur.execute(
        """
        SELECT pc.*, f.name as farmer_name, f.district, f.phone, f.phone_type
        FROM proactive_calls pc JOIN farmers f ON pc.farmer_id = f.id WHERE pc.id = ?
        """,
        (cid,),
    ).fetchone())
    conn.close()
    return created


@app.get("/api/market/forecast")
def market_forecast(crop: str = "Tomato") -> dict[str, Any]:
    return ai_engine.forecast_mandi_prices(crop)


@app.get("/api/market/snapshot")
def market_snapshot() -> list[dict[str, Any]]:
    crops = ["Tomato", "Onion", "Turmeric", "Chili", "Potato", "Banana", "Paddy"]
    return [ai_engine.forecast_mandi_prices(c) for c in crops]


@app.post("/api/disease/diagnose-image")
async def diagnose_disease_image(
    file: UploadFile = File(...),
    crop: str = Form("Tomato"),
) -> dict[str, Any]:
    contents = await file.read()
    return ai_engine.diagnose_leaf_image(contents, crop=crop)


@app.post("/api/disease/diagnose-voice")
def diagnose_disease_voice(req: VoiceSymptomRequest) -> dict[str, Any]:
    return ai_engine.diagnose_voice_symptoms(req.symptoms_text, req.crop, req.language)


@app.get("/api/market/live")
async def market_live(crop: str = "Tomato") -> dict[str, Any]:
    live_data = await services.fetch_agmarknet_live(crop)
    fc = ai_engine.forecast_mandi_prices(crop)
    return {
        "crop": crop,
        "agmarknet_live": live_data is not None,
        "live_records": live_data.get("records", []) if live_data else [],
        **fc,
    }


@app.post("/api/companion/chat")
def companion_chat(req: CompanionChatRequest) -> dict[str, Any]:
    res = ai_engine.companion_reply(sanitize_text(req.message, 500), req.language)
    conn = get_connection()
    conn.execute(
        "INSERT INTO ai_chat_history (user_id, language, user_message, assistant_reply, intent, created_at) VALUES (1, ?, ?, ?, ?, ?)",
        (req.language, sanitize_text(req.message, 500), res["reply"], res["intent"], datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    conn.close()
    return res


@app.post("/api/ivr/turn")
def ivr_turn(req: IVRTurnRequest) -> dict[str, Any]:
    return ai_engine.handle_ivr_turn(req.dtmf, req.spoken_text, req.language, req.farmer_id)


@app.get("/api/schemes")
def list_schemes() -> list[dict[str, Any]]:
    conn = get_connection()
    rows = conn.execute("SELECT * FROM schemes").fetchall()
    conn.close()
    res = []
    for r in rows:
        d = dict(r)
        d["steps"] = json.loads(d.pop("steps_json"))
        res.append(d)
    return res


@app.post("/api/schemes/check")
def check_schemes(req: SchemeCheckRequest) -> list[dict[str, Any]]:
    schemes = list_schemes()
    matched = []
    for s in schemes:
        eligible = True
        reason = "Fully eligible based on your Digital Farm Profile."
        if s["max_land_acres"] is not None and req.land_acres > s["max_land_acres"]:
            eligible = False
            reason = f"Land size ({req.land_acres} ac) exceeds small/marginal cap ({s['max_land_acres']} ac)."
        if s["code"] == "PM-KUSUM" and not req.has_irrigation:
            eligible = False
            reason = "Requires an active borewell or open-well irrigation source."
        if s["code"] == "KCC" and req.trust_score >= 85:
            reason = f"Fast-track eligible! Your {req.trust_score}/100 Trust Score serves as verified farm cashflow proof."
        matched.append({**s, "eligible": eligible, "eligibility_reason": reason})
    return matched


@app.post("/api/telephony/twilio/voice")
def twilio_inbound_voice(language: str = "Tamil") -> Response:
    """Twilio Toll-Free (1800) inbound webhook returning TwiML Gather for DTMF + speech."""
    turn = ai_engine.handle_ivr_turn(dtmf=None, spoken_text=None, language=language, farmer_id=1)
    voice_lang = "ta-IN" if language == "Tamil" else "en-IN"
    msg = xml_escape(turn["ivr_english_gloss"] if voice_lang == "en-IN" else turn["ivr_audio_text"])
    twiml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        f'<Gather input="dtmf speech" numDigits="1" timeout="6" language="{voice_lang}" action="/api/telephony/twilio/gather?language={xml_escape(language)}" method="POST">'
        f'<Say language="{voice_lang}">{msg}</Say>'
        "</Gather>"
        f'<Say language="{voice_lang}">Thank you for calling Uzhavan Link.</Say>'
        "</Response>"
    )
    return Response(content=twiml, media_type="application/xml")


@app.post("/api/telephony/twilio/gather")
def twilio_gather_handler(
    Digits: str = Form(""),
    SpeechResult: str = Form(""),
    From: str = Form("+919842211409"),
    language: str = Query("Tamil"),
) -> Response:
    """Handle Twilio DTMF keypad press or speech transcription and persist voice listings."""
    turn = ai_engine.handle_ivr_turn(
        dtmf=Digits or None,
        spoken_text=SpeechResult or None,
        language=language,
        farmer_id=1,
    )
    if turn.get("parsed_listing"):
        p = turn["parsed_listing"]
        create_listing(
            ListingCreateRequest(
                farmer_id=1,
                crop=p["crop"],
                variety=p["variety"],
                quantity_kg=p["quantity_kg"],
                grade=p["grade"],
                asking_price=p["asking_price"],
                district=p["district"],
                channel="ivr",
                language=language,
                voice_transcript=SpeechResult,
            )
        )
    voice_lang = "ta-IN" if language == "Tamil" else "en-IN"
    msg = xml_escape(turn["ivr_english_gloss"] if voice_lang == "en-IN" else turn["ivr_audio_text"])
    twiml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        f'<Say language="{voice_lang}">{msg}</Say>'
        f'<Redirect method="POST">/api/telephony/twilio/voice?language={xml_escape(language)}</Redirect>'
        "</Response>"
    )
    return Response(content=twiml, media_type="application/xml")


@app.get("/api/telephony/exotel/ivr")
def exotel_passthrough_ivr(
    CallSid: str = "demo-call",
    From: str = "09842211409",
    digits: str = "",
    speech_text: str = "",
    language: str = "Tamil",
) -> dict[str, Any]:
    """Exotel India Toll-Free / Missed-Call Passthru Applet webhook."""
    clean_digits = digits.strip('"')
    turn = ai_engine.handle_ivr_turn(
        dtmf=clean_digits or None,
        spoken_text=speech_text or None,
        language=language,
        farmer_id=1,
    )
    return {
        "call_sid": CallSid,
        "caller": From,
        "tts_prompt": turn["ivr_audio_text"],
        "english_gloss": turn["ivr_english_gloss"],
        "step": turn["step"],
    }


WEB_UI_DIR = Path(__file__).resolve().parent.parent / "web"
FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
STATIC_ROOT = WEB_UI_DIR if WEB_UI_DIR.exists() else FRONTEND_DIST

if STATIC_ROOT.exists():
    assets_dir = STATIC_ROOT / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str) -> FileResponse:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        candidate = STATIC_ROOT / full_path
        target = candidate if (full_path and candidate.is_file()) else (STATIC_ROOT / "index.html")
        return FileResponse(
            target,
            headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
        )
