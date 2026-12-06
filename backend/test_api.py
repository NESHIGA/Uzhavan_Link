"""Automated verification suite for Uzhavan Link AgriOS backend (v1 + v2 APIs)."""

import asyncio
import io
import random
from PIL import Image
from fastapi.datastructures import UploadFile

import ai_engine
import database
import main
import routes_v2

if hasattr(asyncio, "WindowsSelectorEventLoopPolicy"):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def _run_coro_sync(coro):
    """Drive a simple coroutine that completes without external I/O wait."""
    try:
        coro.send(None)
    except StopIteration as stop:
        return stop.value
    finally:
        coro.close()


def run_tests() -> None:
    database.init_db()
    assert main.health_check()["status"] == "ok"

    # 1. Config & Public Readiness
    cfg = routes_v2.get_public_config()
    assert cfg["db_backend"] in ("sqlite", "mongodb")

    # 2. Auth JWT (login seeded user + register new user + /me)
    login_res = routes_v2.login_user(routes_v2.LoginRequest(phone="9876543210", password="Farmer@2026"))
    assert login_res["access_token"] and login_res["user"]["phone"] == "9876543210"

    rand_phone = f"98{random.randint(10000000, 99999999)}"
    reg_res = routes_v2.register_user(
        routes_v2.RegisterRequest(phone=rand_phone, name="Test Farmer", password="Farmer@2026", role="farmer")
    )
    assert reg_res["user"]["phone"] == rand_phone
    payload = {"sub": str(reg_res["user"]["id"]), "phone": rand_phone, "role": "farmer", "name": "Test Farmer"}
    assert routes_v2.get_me(payload)["user"]["name"] == "Test Farmer"

    # 3. Profile CRUD
    prof = routes_v2.update_profile(
        routes_v2.ProfileUpdateRequest(district="Erode", farm_size_acres=4.5, dark_mode=True),
        payload,
    )
    assert prof["district"] == "Erode" and prof["dark_mode"] is True

    print("Step 1-3 OK", flush=True)
    # 4. Marketplace Search, Filter, Sort, Pagination, Create, Edit, Delete, Wishlist
    mkt = routes_v2.search_products(q="Tomato", category="all", district="all", grade="all", sort="newest", page=1, page_size=5, user_payload=payload)
    assert mkt["total"] >= 1
    first_id = mkt["items"][0]["id"]
    wish = routes_v2.toggle_wishlist(first_id, payload)
    assert isinstance(wish["wishlisted"], bool)

    img = Image.new("RGB", (64, 64), (40, 140, 50))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    up_file = UploadFile(filename="test.png", file=buf, headers={"content-type": "image/png"})
    created_prod = routes_v2.create_product(
        crop="Brinjal",
        variety="Ujala",
        quantity_kg=120,
        grade="A",
        asking_price=28,
        district="Coimbatore",
        category="Vegetables",
        description="Fresh brinjal",
        file=up_file,
        payload=payload,
    )
    assert created_prod["crop"] == "Brinjal" and created_prod["image_url"].startswith("/uploads/products/")
    edited = routes_v2.update_product(created_prod["id"], routes_v2.ProductUpdateRequest(asking_price=30), payload)
    assert edited["asking_price"] == 30
    assert routes_v2.delete_product(created_prod["id"], payload)["status"] == "deleted"

    print("Step 4 OK", flush=True)
    # 5. Orders, Invoices, Payments, Ratings & Farmer Analytics
    orders = main.list_orders()
    assert len(orders) >= 1
    inv = routes_v2.get_order_invoice(orders[0]["id"])
    assert inv["invoice_number"].startswith("INV-")
    assert len(routes_v2.list_payments()) >= 1
    assert routes_v2.farmer_analytics()["total_orders"] >= 1

    print("Step 5 OK", flush=True)
    # 6. Notifications, Global Search, Diseases, Chat & Companion History
    assert "items" in routes_v2.list_notifications(payload)
    srch = routes_v2.global_search("Tomato")
    assert len(srch["products"]) >= 1
    assert len(routes_v2.list_diseases()) >= 4

    chat_msg = _run_coro_sync(routes_v2.send_chat_message(routes_v2.ChatSendRequest(receiver_id=2, message="Hello buyer"), payload))
    assert chat_msg["message"] == "Hello buyer"
    assert len(routes_v2.get_chat_messages(2, payload)) >= 1

    comp = main.companion_chat(main.CompanionChatRequest(message="Suggest fertilizer for tomato", language="English"))
    assert comp["intent"] == "FERTILIZER_ADVICE"
    assert len(routes_v2.get_ai_chat_history({"sub": "1"})) >= 1

    print("Step 6 OK", flush=True)
    # 7. Existing AgriOS Core Checks (Voice, Aggregation, Negotiation, Forecast, CV, IVR, Telephony)
    parsed = main.parse_voice_listing(main.VoiceParseRequest(transcript="250 kg Grade A Tomato in Pollachi", language="English"))
    assert parsed["crop"] == "Tomato"
    proc = main.match_procurement(main.ProcurementMatchRequest(crop="Tomato", target_qty_kg=500, buyer_id=1, min_grade="B"))
    assert proc["allocated_qty_kg"] >= 500
    neg = main.evaluate_negotiation(main.NegotiationRequest(crop="Tomato", grade="A", offered_price=10, distance_km=25, quantity_kg=250))
    assert neg["verdict"] == "EXPLOITATIVE_LOW"
    assert len(main.market_forecast("Tomato")["forecast"]) == 7

    buf.seek(0)
    cv = ai_engine.diagnose_leaf_image(buf.getvalue(), crop="Tomato")
    assert cv["disease"] == "Healthy Crop Canopy" and "prevention_tips" in cv

    assert main.twilio_inbound_voice(language="English").media_type == "application/xml"
    assert main.exotel_passthrough_ivr(digits='"2"', language="Tamil")["step"] == "RATES_PLAYED"

    print("Step 7 OK", flush=True)
    # 8. Admin Overview, Users, Audit Logs & Error Monitor
    adm_ov = routes_v2.admin_overview(payload)
    assert adm_ov["users"] >= 2 and adm_ov["audit_events"] >= 1
    assert len(routes_v2.admin_audit_logs(payload)) >= 1
    assert isinstance(routes_v2.admin_error_logs(payload), list)

    # 9. Open-Meteo Weather URL/Advisory helper check (live HTTP checked when server runs outside sandbox)
    advice = routes_v2.services._derive_farming_advice(32.0, 0.0, 10.0, 20.0)
    assert "Favorable" in advice

    print("ALL_PRODUCTION_TESTS_PASSED", flush=True)


if __name__ == "__main__":
    run_tests()
