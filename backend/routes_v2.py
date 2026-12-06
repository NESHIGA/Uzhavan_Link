"""Production API routes for Auth (JWT/Firebase), Profile CRUD, Marketplace CRUD, Orders/Payments, Weather, Chat, Notifications, and Global Search."""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from pydantic import BaseModel, Field

import ai_engine
import services
from config import settings
from database import compute_trust_score, get_connection
from repository import repo
from security import (
    create_access_token,
    get_current_user_payload,
    get_optional_user_payload,
    hash_password,
    sanitize_text,
    verify_firebase_id_token,
    verify_password,
)

router = APIRouter()

UPLOAD_DIR = Path(__file__).resolve().parent / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def _save_upload(file: UploadFile, subdir: str) -> str:
    """Validate image upload and persist under backend/uploads/<subdir>/."""
    allowed_types = {"image/jpeg", "image/png", "image/webp", "image/gif"}
    if file.content_type and file.content_type.lower() not in allowed_types:
        raise HTTPException(status_code=400, detail="Only JPEG, PNG, WEBP, or GIF images are allowed.")
    ext = Path(file.filename or "upload.png").suffix.lower()
    if ext not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
        ext = ".png"
    target_dir = UPLOAD_DIR / subdir
    target_dir.mkdir(parents=True, exist_ok=True)
    fname = f"{uuid.uuid4().hex[:16]}{ext}"
    data = file.file.read()
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image size must be under 5 MB.")
    (target_dir / fname).write_bytes(data)
    return f"/uploads/{subdir}/{fname}"


def _create_notification(user_id: int, category: str, title: str, body: str) -> None:
    conn = get_connection()
    conn.execute(
        "INSERT INTO notifications (user_id, category, title, body, is_read, created_at) VALUES (?, ?, ?, ?, 0, ?)",
        (user_id, category, sanitize_text(title, 120), sanitize_text(body, 400), datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    conn.close()


def record_audit(user_id: int, actor: str, action: str, resource: str, details: str = "") -> None:
    """Persist security and operational audit trails into audit_logs."""
    conn = get_connection()
    conn.execute(
        "INSERT INTO audit_logs (user_id, actor, action, resource, details, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (user_id, sanitize_text(actor, 80), sanitize_text(action, 40), sanitize_text(resource, 80), sanitize_text(details, 300), datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    conn.close()


def record_error(path: str, method: str, error_type: str, message: str) -> None:
    """Persist runtime API errors for observability in Admin Error Monitor."""
    conn = get_connection()
    conn.execute(
        "INSERT INTO error_logs (path, method, error_type, message, created_at) VALUES (?, ?, ?, ?, ?)",
        (sanitize_text(path, 120), sanitize_text(method, 12), sanitize_text(error_type, 80), sanitize_text(message, 400), datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    conn.close()


# ---------- Schemas ----------
class RegisterRequest(BaseModel):
    phone: str = Field(..., min_length=10, max_length=15)
    name: str = Field(..., min_length=2, max_length=60)
    password: str = Field(..., min_length=8, max_length=64)
    role: str = Field("farmer")
    email: str = ""
    district: str = "Coimbatore"
    village: str = "Pollachi"
    state: str = "Tamil Nadu"


class LoginRequest(BaseModel):
    phone: str
    password: str


class FirebaseLoginRequest(BaseModel):
    id_token: str
    role: str = "farmer"
    name: str = ""


class ProfileUpdateRequest(BaseModel):
    name: str | None = None
    email: str | None = None
    village: str | None = None
    district: str | None = None
    state: str | None = None
    farm_size_acres: float | None = None
    crop_details: str | None = None
    experience_years: int | None = None
    languages: list[str] | None = None
    dark_mode: bool | None = None
    notifications_enabled: bool | None = None
    privacy_public: bool | None = None


class ProductUpdateRequest(BaseModel):
    crop: str | None = None
    variety: str | None = None
    quantity_kg: float | None = None
    grade: str | None = None
    asking_price: float | None = None
    district: str | None = None
    category: str | None = None
    description: str | None = None
    status: str | None = None


class OrderStatusActionRequest(BaseModel):
    action: str  # ACCEPT, REJECT, CANCEL, INSPECT, TRANSIT, DELIVER, RELEASE_PAYMENT
    reason: str = ""


class ChatSendRequest(BaseModel):
    receiver_id: int
    message: str = ""
    image_url: str = ""


class RatingRequest(BaseModel):
    order_id: int
    farmer_id: int
    stars: int = Field(..., ge=1, le=5)
    review: str = ""


# ---------- Public Runtime Config ----------
@router.get("/api/config/public")
def get_public_config() -> dict[str, Any]:
    return {**settings.public_config(), **repo.health_details()}


# ---------- JWT & Firebase Authentication ----------
@router.post("/api/auth/register", status_code=status.HTTP_201_CREATED)
def register_user(req: RegisterRequest) -> dict[str, Any]:
    digits = re.sub(r"\D", "", req.phone)[-10:]
    if not re.match(r"^[6-9]\d{9}$", digits):
        raise HTTPException(status_code=400, detail="Enter a valid 10-digit Indian mobile number starting with 6-9.")
    if repo.get_user_by_phone(digits):
        raise HTTPException(status_code=409, detail="Mobile number already registered. Please log in.")
    role = "buyer" if req.role.lower() == "buyer" else "farmer"
    now = datetime.now().isoformat(timespec="seconds")
    user = repo.create_user(
        {
            "phone": digits,
            "name": sanitize_text(req.name, 60),
            "role": role,
            "email": sanitize_text(req.email, 120),
            "password_hash": hash_password(req.password),
            "village": sanitize_text(req.village, 60),
            "district": sanitize_text(req.district, 60),
            "state": sanitize_text(req.state, 60),
            "created_at": now,
        }
    )
    token = create_access_token(user["id"], user["phone"], user["role"], user["name"])
    record_audit(user["id"], user["name"], "REGISTER", f"user:{user['id']}", f"Registered as {role}")
    return {"access_token": token, "token_type": "bearer", "user": user}


@router.post("/api/auth/login")
def login_user(req: LoginRequest) -> dict[str, Any]:
    digits = re.sub(r"\D", "", req.phone)[-10:]
    conn = get_connection()
    row = conn.execute("SELECT * FROM users WHERE phone = ?", (digits,)).fetchone()
    conn.close()
    if not row or not verify_password(req.password, row["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid mobile number or password.")
    user = repo._format_user(dict(row))
    token = create_access_token(user["id"], user["phone"], user["role"], user["name"])
    record_audit(user["id"], user["name"], "LOGIN", f"user:{user['id']}", "JWT session issued")
    return {"access_token": token, "token_type": "bearer", "user": user}


@router.post("/api/auth/firebase-login")
def firebase_phone_login(req: FirebaseLoginRequest) -> dict[str, Any]:
    decoded = verify_firebase_id_token(req.id_token)
    raw_phone = decoded.get("phone_number", "")
    digits = re.sub(r"\D", "", raw_phone)[-10:]
    if not digits:
        raise HTTPException(status_code=400, detail="Firebase token did not contain a verified phone number.")
    user = repo.get_user_by_phone(digits)
    if not user:
        role = "buyer" if req.role.lower() == "buyer" else "farmer"
        user = repo.create_user(
            {
                "phone": digits,
                "name": sanitize_text(req.name or f"Uzhavan {role.title()}", 60),
                "role": role,
                "password_hash": hash_password(uuid.uuid4().hex),
                "firebase_uid": decoded.get("uid", ""),
                "created_at": datetime.now().isoformat(timespec="seconds"),
            }
        )
    token = create_access_token(user["id"], user["phone"], user["role"], user["name"])
    return {"access_token": token, "token_type": "bearer", "user": user}


@router.get("/api/auth/me")
def get_me(payload: dict[str, Any] = Depends(get_current_user_payload)) -> dict[str, Any]:
    user = repo.get_user_by_id(int(payload["sub"]))
    if not user:
        raise HTTPException(status_code=404, detail="User account not found.")
    return {"user": user}


@router.post("/api/auth/logout")
def logout_user() -> dict[str, str]:
    return {"status": "logged_out"}


# ---------- Profile CRUD & Avatar Upload ----------
@router.get("/api/profile")
def get_profile(payload: dict[str, Any] = Depends(get_current_user_payload)) -> dict[str, Any]:
    user = repo.get_user_by_id(int(payload["sub"]))
    if not user:
        raise HTTPException(status_code=404, detail="Profile not found.")
    return user


@router.put("/api/profile")
def update_profile(req: ProfileUpdateRequest, payload: dict[str, Any] = Depends(get_current_user_payload)) -> dict[str, Any]:
    updates = req.model_dump(exclude_none=True)
    for k in ("name", "email", "village", "district", "state", "crop_details"):
        if k in updates and isinstance(updates[k], str):
            updates[k] = sanitize_text(updates[k], 160)
    updated = repo.update_user(int(payload["sub"]), updates)
    if not updated:
        raise HTTPException(status_code=404, detail="Profile not found.")
    return updated


@router.post("/api/profile/photo")
def upload_profile_photo(
    file: UploadFile = File(...),
    payload: dict[str, Any] = Depends(get_current_user_payload),
) -> dict[str, Any]:
    url = _save_upload(file, "avatars")
    updated = repo.update_user(int(payload["sub"]), {"photo_url": url})
    return {"photo_url": url, "user": updated}


# ---------- Marketplace CRUD, Search, Filter, Sort, Pagination & Wishlist ----------
@router.get("/api/products")
def search_products(
    q: str = "",
    category: str = "",
    district: str = "",
    grade: str = "",
    sort: str = "newest",
    page: int = Query(1, ge=1),
    page_size: int = Query(8, ge=1, le=50),
    user_payload: dict[str, Any] | None = Depends(get_optional_user_payload),
) -> dict[str, Any]:
    conn = get_connection()
    clauses = ["l.status = 'ACTIVE'", "l.remaining_kg > 0"]
    params: list[Any] = []
    if q.strip():
        like = f"%{q.strip()}%"
        clauses.append("(l.crop LIKE ? OR l.variety LIKE ? OR l.district LIKE ? OR f.name LIKE ?)")
        params.extend([like, like, like, like])
    if category.strip() and category.lower() != "all":
        clauses.append("LOWER(COALESCE(l.category, 'Vegetables')) = LOWER(?)")
        params.append(category.strip())
    if district.strip() and district.lower() != "all":
        clauses.append("LOWER(l.district) = LOWER(?)")
        params.append(district.strip())
    if grade.strip() and grade.lower() != "all":
        clauses.append("UPPER(l.grade) = UPPER(?)")
        params.append(grade.strip())

    order_sql = {
        "price_asc": "l.asking_price ASC",
        "price_desc": "l.asking_price DESC",
        "rating": "f.trust_score DESC",
        "newest": "l.id DESC",
    }.get(sort, "l.id DESC")

    where_sql = " AND ".join(clauses)
    total = conn.execute(
        f"SELECT COUNT(*) FROM listings l JOIN farmers f ON l.farmer_id = f.id WHERE {where_sql}",
        params,
    ).fetchone()[0]

    offset = (page - 1) * page_size
    rows = conn.execute(
        f"""
        SELECT l.*, f.name as farmer_name, f.village, f.trust_score, f.trust_tier, f.phone_type, f.avg_rating, f.user_id as farmer_user_id
        FROM listings l JOIN farmers f ON l.farmer_id = f.id
        WHERE {where_sql}
        ORDER BY {order_sql}
        LIMIT ? OFFSET ?
        """,
        (*params, page_size, offset),
    ).fetchall()

    wish_ids: set[int] = set()
    if user_payload:
        wrows = conn.execute("SELECT listing_id FROM wishlist WHERE user_id = ?", (int(user_payload["sub"]),)).fetchall()
        wish_ids = {int(r[0]) for r in wrows}
    conn.close()

    items = []
    for r in rows:
        d = dict(r)
        d["wishlisted"] = d["id"] in wish_ids
        items.append(d)

    total_pages = max(1, (total + page_size - 1) // page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size, "total_pages": total_pages}


@router.post("/api/products", status_code=status.HTTP_201_CREATED)
def create_product(
    crop: str = Form(...),
    variety: str = Form("Local Fresh"),
    quantity_kg: float = Form(...),
    grade: str = Form("A"),
    asking_price: float = Form(...),
    district: str = Form("Coimbatore"),
    category: str = Form("Vegetables"),
    description: str = Form(""),
    file: UploadFile | None = File(None),
    payload: dict[str, Any] = Depends(get_current_user_payload),
) -> dict[str, Any]:
    if quantity_kg <= 0 or asking_price <= 0:
        raise HTTPException(status_code=400, detail="Quantity and asking price must be positive.")
    image_url = _save_upload(file, "products") if file and file.filename else ""
    mn, md, mx = ai_engine.get_crop_benchmark(crop)
    grade_mult = {"A": 1.04, "B": 0.96, "C": 0.85}.get(grade.upper(), 1.0)
    now_str = datetime.now().isoformat(timespec="seconds")
    today_str = datetime.now().strftime("%Y-%m-%d")

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO listings (
            farmer_id, crop, variety, quantity_kg, remaining_kg, grade,
            asking_price, fair_price_min, fair_price_modal, fair_price_max,
            district, harvest_date, channel, language, voice_transcript, status,
            created_at, category, image_url, description
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'app', 'English', '', 'ACTIVE', ?, ?, ?, ?)
        """,
        (
            1,
            sanitize_text(crop, 60),
            sanitize_text(variety, 60),
            quantity_kg,
            quantity_kg,
            grade.upper()[:1],
            asking_price,
            round(mn * grade_mult, 1),
            round(md * grade_mult, 1),
            round(mx * grade_mult, 1),
            sanitize_text(district, 60),
            today_str,
            now_str,
            sanitize_text(category, 40),
            image_url,
            sanitize_text(description, 400),
        ),
    )
    new_id = cur.lastrowid
    conn.commit()
    row = dict(
        cur.execute(
            """
            SELECT l.*, f.name as farmer_name, f.village, f.trust_score, f.trust_tier, f.phone_type
            FROM listings l JOIN farmers f ON l.farmer_id = f.id WHERE l.id = ?
            """,
            (new_id,),
        ).fetchone()
    )
    conn.close()
    _create_notification(int(payload["sub"]), "PRICE", f"Product Listed: {crop}", f"{quantity_kg} kg Grade {grade} listed at ₹{asking_price}/kg.")
    record_audit(int(payload["sub"]), payload.get("name", "Farmer"), "CREATE_PRODUCT", f"listing:{new_id}", f"{crop} {quantity_kg}kg @ ₹{asking_price}")
    return row


@router.put("/api/products/{listing_id}")
def update_product(
    listing_id: int,
    req: ProductUpdateRequest,
    payload: dict[str, Any] = Depends(get_current_user_payload),
) -> dict[str, Any]:
    updates = req.model_dump(exclude_none=True)
    if not updates:
        raise HTTPException(status_code=400, detail="No update fields supplied.")
    fields = []
    vals: list[Any] = []
    for k, v in updates.items():
        if isinstance(v, str):
            v = sanitize_text(v, 300)
        fields.append(f"{k} = ?")
        vals.append(v)
        if k == "quantity_kg":
            fields.append("remaining_kg = ?")
            vals.append(v)
    vals.append(listing_id)
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(f"UPDATE listings SET {', '.join(fields)} WHERE id = ?", vals)
    if cur.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Listing not found.")
    conn.commit()
    row = dict(
        cur.execute(
            "SELECT l.*, f.name as farmer_name, f.village, f.trust_score, f.trust_tier FROM listings l JOIN farmers f ON l.farmer_id = f.id WHERE l.id = ?",
            (listing_id,),
        ).fetchone()
    )
    conn.close()
    return row


@router.delete("/api/products/{listing_id}")
def delete_product(listing_id: int, payload: dict[str, Any] = Depends(get_current_user_payload)) -> dict[str, str]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE listings SET status = 'DELETED' WHERE id = ?", (listing_id,))
    if cur.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Listing not found.")
    conn.commit()
    conn.close()
    return {"status": "deleted"}


@router.post("/api/wishlist/{listing_id}")
def toggle_wishlist(listing_id: int, payload: dict[str, Any] = Depends(get_current_user_payload)) -> dict[str, Any]:
    uid = int(payload["sub"])
    conn = get_connection()
    existing = conn.execute("SELECT id FROM wishlist WHERE user_id = ? AND listing_id = ?", (uid, listing_id)).fetchone()
    if existing:
        conn.execute("DELETE FROM wishlist WHERE id = ?", (existing["id"],))
        wishlisted = False
    else:
        conn.execute(
            "INSERT INTO wishlist (user_id, listing_id, created_at) VALUES (?, ?, ?)",
            (uid, listing_id, datetime.now().isoformat(timespec="seconds")),
        )
        wishlisted = True
    conn.commit()
    conn.close()
    return {"listing_id": listing_id, "wishlisted": wishlisted}


# ---------- Order Lifecycle, Invoices, Payments & Farmer Ratings ----------
@router.post("/api/orders/{order_id}/status")
def transition_order_status(
    order_id: int,
    req: OrderStatusActionRequest,
    payload: dict[str, Any] = Depends(get_current_user_payload),
) -> dict[str, Any]:
    action_map = {
        "ACCEPT": ("ESCROW_FUNDED", "ESCROW_LOCKED"),
        "INSPECT": ("INSPECTION_PASSED", "ESCROW_LOCKED"),
        "TRANSIT": ("IN_TRANSIT", "ESCROW_LOCKED"),
        "DELIVER": ("DELIVERED", "READY_FOR_PAYOUT"),
        "RELEASE_PAYMENT": ("UPI_RELEASED", "RELEASED"),
        "REJECT": ("REJECTED", "REFUNDED"),
        "CANCEL": ("CANCELLED", "REFUNDED"),
    }
    act = req.action.upper()
    if act not in action_map:
        raise HTTPException(status_code=400, detail="Invalid order action.")
    new_escrow, new_pay = action_map[act]
    now = datetime.now().isoformat(timespec="seconds")

    conn = get_connection()
    row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Order not found.")
    conn.execute(
        "UPDATE orders SET escrow_status = ?, payment_status = ?, cancelled_reason = ?, updated_at = ? WHERE id = ?",
        (new_escrow, new_pay, sanitize_text(req.reason, 200), now, order_id),
    )
    conn.execute("UPDATE payments SET status = ? WHERE order_id = ?", (new_pay, order_id))
    conn.commit()
    updated = dict(
        conn.execute(
            "SELECT o.*, b.name as buyer_name, b.category as buyer_category, b.district as buyer_district FROM orders o JOIN buyers b ON o.buyer_id = b.id WHERE o.id = ?",
            (order_id,),
        ).fetchone()
    )
    conn.close()
    updated["items"] = json.loads(updated.pop("items_json"))
    _create_notification(int(payload["sub"]), "ORDER", f"Order {updated['batch_code']} -> {new_escrow}", f"{updated['crop']} ({updated['total_quantity_kg']} kg) updated.")
    record_audit(int(payload["sub"]), payload.get("name", "User"), f"ORDER_{act}", f"order:{order_id}", f"{updated['batch_code']} -> {new_escrow}")
    return updated


@router.get("/api/orders/{order_id}/invoice")
def get_order_invoice(order_id: int) -> dict[str, Any]:
    conn = get_connection()
    row = conn.execute(
        "SELECT o.*, b.name as buyer_name, b.category as buyer_category, b.district as buyer_district FROM orders o JOIN buyers b ON o.buyer_id = b.id WHERE o.id = ?",
        (order_id,),
    ).fetchone()
    pay = conn.execute("SELECT * FROM payments WHERE order_id = ?", (order_id,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Order not found.")
    subtotal = float(row["total_amount"])
    logistics_fee = round(float(row["transport_km"]) * 2.5, 2)
    platform_fee = 0.0  # 0% fee for verified AgriOS direct farm supply
    return {
        "invoice_number": f"INV-{row['batch_code']}",
        "issued_at": row["created_at"],
        "batch_code": row["batch_code"],
        "buyer_name": row["buyer_name"],
        "buyer_district": row["buyer_district"],
        "crop": row["crop"],
        "quantity_kg": row["total_quantity_kg"],
        "unit_price_inr": row["agreed_price_per_kg"],
        "subtotal_inr": subtotal,
        "logistics_estimate_inr": logistics_fee,
        "platform_fee_inr": platform_fee,
        "grand_total_inr": round(subtotal + logistics_fee, 2),
        "payment_status": pay["status"] if pay else row["escrow_status"],
        "transaction_ref": pay["transaction_ref"] if pay else "ESCROW-PENDING",
        "items": json.loads(row["items_json"]),
    }


@router.get("/api/payments")
def list_payments() -> list[dict[str, Any]]:
    conn = get_connection()
    rows = [
        dict(r)
        for r in conn.execute(
            "SELECT p.*, b.name as buyer_name FROM payments p LEFT JOIN buyers b ON p.buyer_id = b.id ORDER BY p.id DESC"
        ).fetchall()
    ]
    conn.close()
    return rows


@router.post("/api/ratings", status_code=status.HTTP_201_CREATED)
def rate_farmer(req: RatingRequest, payload: dict[str, Any] = Depends(get_current_user_payload)) -> dict[str, Any]:
    conn = get_connection()
    farmer = conn.execute("SELECT * FROM farmers WHERE id = ?", (req.farmer_id,)).fetchone()
    if not farmer:
        conn.close()
        raise HTTPException(status_code=404, detail="Farmer not found.")
    now = datetime.now().isoformat(timespec="seconds")
    conn.execute(
        "INSERT INTO ratings (order_id, buyer_id, farmer_id, stars, review, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (req.order_id, int(payload["sub"]), req.farmer_id, req.stars, sanitize_text(req.review, 300), now),
    )
    avg_row = conn.execute("SELECT AVG(stars) as a, COUNT(*) as c FROM ratings WHERE farmer_id = ?", (req.farmer_id,)).fetchone()
    blended_rating = round((farmer["avg_rating"] * 5 + float(avg_row["a"] or req.stars)) / 6, 2)
    new_score, new_tier = compute_trust_score(
        farmer["on_time_rate"],
        blended_rating,
        farmer["quality_consistency"],
        farmer["dispute_free_rate"],
        farmer["repeat_buyers"],
        farmer["completed_orders"] + 1,
    )
    conn.execute(
        "UPDATE farmers SET avg_rating = ?, trust_score = ?, trust_tier = ?, completed_orders = completed_orders + 1 WHERE id = ?",
        (blended_rating, new_score, new_tier, req.farmer_id),
    )
    conn.commit()
    conn.close()
    return {"farmer_id": req.farmer_id, "new_avg_rating": blended_rating, "new_trust_score": new_score, "new_trust_tier": new_tier}


# ---------- Farmer Analytics, Announcements, Weather & Global Search ----------
@router.get("/api/farmer/analytics")
def farmer_analytics() -> dict[str, Any]:
    conn = get_connection()
    farmer = dict(conn.execute("SELECT * FROM farmers WHERE id = 1").fetchone())
    listings = conn.execute("SELECT COUNT(*) as c, COALESCE(SUM(remaining_kg), 0) as kg FROM listings WHERE status = 'ACTIVE'").fetchone()
    orders = [dict(r) for r in conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()]
    conn.close()
    total_income = sum(float(o["total_amount"]) for o in orders if o["escrow_status"] != "CANCELLED" and o["escrow_status"] != "REJECTED")
    return {
        "farmer_name": farmer["name"],
        "trust_score": farmer["trust_score"],
        "trust_tier": farmer["trust_tier"],
        "avg_rating": farmer["avg_rating"],
        "active_products": listings["c"],
        "available_stock_kg": round(listings["kg"], 1),
        "total_orders": len(orders),
        "total_income_inr": round(total_income, 2),
        "seasonal_yields": json.loads(farmer["seasonal_yields_json"]),
    }


@router.get("/api/announcements")
def list_announcements() -> list[dict[str, Any]]:
    conn = get_connection()
    rows = [dict(r) for r in conn.execute("SELECT * FROM announcements ORDER BY id DESC").fetchall()]
    conn.close()
    return rows


@router.get("/api/weather")
async def get_weather(district: str = "Coimbatore", lat: float | None = None, lng: float | None = None) -> dict[str, Any]:
    return await services.fetch_live_weather(district=district, lat=lat, lng=lng)


@router.get("/api/diseases")
def list_diseases() -> list[dict[str, Any]]:
    conn = get_connection()
    rows = [dict(r) for r in conn.execute("SELECT * FROM diseases").fetchall()]
    conn.close()
    return rows


@router.get("/api/search")
def global_search(q: str = Query(..., min_length=1)) -> dict[str, Any]:
    like = f"%{q.strip()}%"
    conn = get_connection()
    farmers = [dict(r) for r in conn.execute("SELECT id, name, village, district, trust_score, trust_tier FROM farmers WHERE name LIKE ? OR district LIKE ? OR village LIKE ? LIMIT 6", (like, like, like)).fetchall()]
    products = [dict(r) for r in conn.execute("SELECT id, crop, variety, district, grade, asking_price, remaining_kg FROM listings WHERE status = 'ACTIVE' AND (crop LIKE ? OR variety LIKE ? OR district LIKE ?) LIMIT 6", (like, like, like)).fetchall()]
    schemes = [dict(r) for r in conn.execute("SELECT code, name, category, benefit_summary FROM schemes WHERE name LIKE ? OR category LIKE ? OR benefit_summary LIKE ? LIMIT 5", (like, like, like)).fetchall()]
    diseases = [dict(r) for r in conn.execute("SELECT code, name, crop, severity, organic_treatment FROM diseases WHERE name LIKE ? OR crop LIKE ? OR description LIKE ? LIMIT 5", (like, like, like)).fetchall()]
    prices = [dict(r) for r in conn.execute("SELECT crop, mandi_name, district, modal_price, price_date FROM mandi_prices WHERE crop LIKE ? OR mandi_name LIKE ? OR district LIKE ? ORDER BY price_date DESC LIMIT 6", (like, like, like)).fetchall()]
    conn.close()
    return {"query": q, "farmers": farmers, "products": products, "schemes": schemes, "diseases": diseases, "market_prices": prices}


# ---------- Notifications ----------
@router.get("/api/notifications")
def list_notifications(user_payload: dict[str, Any] | None = Depends(get_optional_user_payload)) -> dict[str, Any]:
    uid = int(user_payload["sub"]) if user_payload else 1
    conn = get_connection()
    rows = [dict(r) for r in conn.execute("SELECT * FROM notifications WHERE user_id IN (?, 1) ORDER BY id DESC LIMIT 30", (uid,)).fetchall()]
    unread = sum(1 for r in rows if not r["is_read"])
    conn.close()
    return {"items": rows, "unread_count": unread}


@router.post("/api/notifications/{notif_id}/read")
def mark_notification_read(notif_id: int) -> dict[str, str]:
    conn = get_connection()
    conn.execute("UPDATE notifications SET is_read = 1 WHERE id = ?", (notif_id,))
    conn.commit()
    conn.close()
    return {"status": "read"}


@router.post("/api/notifications/read-all")
def mark_all_notifications_read() -> dict[str, str]:
    conn = get_connection()
    conn.execute("UPDATE notifications SET is_read = 1")
    conn.commit()
    conn.close()
    return {"status": "all_read"}


# ---------- Realtime Chat (REST + WebSockets) ----------
@router.get("/api/chats/conversations")
def list_conversations(user_payload: dict[str, Any] | None = Depends(get_optional_user_payload)) -> list[dict[str, Any]]:
    uid = int(user_payload["sub"]) if user_payload else 1
    conn = get_connection()
    users = [dict(r) for r in conn.execute("SELECT id, name, role, district, photo_url FROM users WHERE id != ?", (uid,)).fetchall()]
    convs = []
    for u in users:
        last_msg = conn.execute(
            "SELECT * FROM chats WHERE (sender_id = ? AND receiver_id = ?) OR (sender_id = ? AND receiver_id = ?) ORDER BY id DESC LIMIT 1",
            (uid, u["id"], u["id"], uid),
        ).fetchone()
        unread = conn.execute(
            "SELECT COUNT(*) FROM chats WHERE sender_id = ? AND receiver_id = ? AND seen = 0",
            (u["id"], uid),
        ).fetchone()[0]
        convs.append({
            "peer_id": u["id"],
            "peer_name": u["name"],
            "peer_role": u["role"],
            "district": u["district"],
            "photo_url": u["photo_url"],
            "last_message": last_msg["message"] if last_msg else "Start a conversation",
            "last_at": last_msg["created_at"] if last_msg else "",
            "unread_count": unread,
        })
    conn.close()
    return convs


@router.get("/api/chats/{peer_id}")
def get_chat_messages(peer_id: int, user_payload: dict[str, Any] | None = Depends(get_optional_user_payload)) -> list[dict[str, Any]]:
    uid = int(user_payload["sub"]) if user_payload else 1
    conn = get_connection()
    conn.execute("UPDATE chats SET seen = 1 WHERE sender_id = ? AND receiver_id = ?", (peer_id, uid))
    conn.commit()
    rows = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM chats WHERE (sender_id = ? AND receiver_id = ?) OR (sender_id = ? AND receiver_id = ?) ORDER BY id ASC",
            (uid, peer_id, peer_id, uid),
        ).fetchall()
    ]
    conn.close()
    return rows


@router.post("/api/chats/send", status_code=status.HTTP_201_CREATED)
async def send_chat_message(
    req: ChatSendRequest,
    user_payload: dict[str, Any] | None = Depends(get_optional_user_payload),
) -> dict[str, Any]:
    uid = int(user_payload["sub"]) if user_payload else 1
    if not req.message.strip() and not req.image_url:
        raise HTTPException(status_code=400, detail="Message or image cannot be empty.")
    now = datetime.now().isoformat(timespec="seconds")
    clean_msg = sanitize_text(req.message, 1000)
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO chats (sender_id, receiver_id, message, image_url, seen, created_at) VALUES (?, ?, ?, ?, 0, ?)",
        (uid, req.receiver_id, clean_msg, req.image_url, now),
    )
    mid = cur.lastrowid
    conn.commit()
    msg_row = dict(cur.execute("SELECT * FROM chats WHERE id = ?", (mid,)).fetchone())
    conn.close()
    await services.chat_manager.send_to_user(req.receiver_id, {"type": "message", "data": msg_row})
    _create_notification(req.receiver_id, "CHAT", "New Chat Message", clean_msg or "Shared an image")
    return msg_row


@router.post("/api/chats/upload-image")
def upload_chat_image(file: UploadFile = File(...)) -> dict[str, str]:
    url = _save_upload(file, "chat")
    return {"image_url": url}


@router.websocket("/ws/chat/{user_id}")
async def websocket_chat(ws: WebSocket, user_id: int) -> None:
    await services.chat_manager.connect(user_id, ws)
    try:
        while True:
            payload = await ws.receive_json()
            ev_type = payload.get("type")
            to_id = int(payload.get("to_id", 0))
            if ev_type == "typing" and to_id:
                await services.chat_manager.send_to_user(to_id, {"type": "typing", "from_id": user_id, "is_typing": bool(payload.get("is_typing"))})
            elif ev_type == "seen" and to_id:
                conn = get_connection()
                conn.execute("UPDATE chats SET seen = 1 WHERE sender_id = ? AND receiver_id = ?", (to_id, user_id))
                conn.commit()
                conn.close()
                await services.chat_manager.send_to_user(to_id, {"type": "seen", "by_id": user_id})
    except WebSocketDisconnect:
        services.chat_manager.disconnect(user_id, ws)


@router.get("/api/companion/history")
def get_ai_chat_history(user_payload: dict[str, Any] | None = Depends(get_optional_user_payload)) -> list[dict[str, Any]]:
    uid = int(user_payload["sub"]) if user_payload else 1
    conn = get_connection()
    rows = [dict(r) for r in conn.execute("SELECT * FROM ai_chat_history WHERE user_id = ? ORDER BY id DESC LIMIT 30", (uid,)).fetchall()]
    conn.close()
    return rows


# ---------- Admin Console: Overview, Audit Logs, Role Management & Error Monitor ----------
class RoleUpdateRequest(BaseModel):
    role: str


@router.get("/api/admin/overview")
def admin_overview(payload: dict[str, Any] = Depends(get_current_user_payload)) -> dict[str, Any]:
    conn = get_connection()
    users_c = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    farmers_c = conn.execute("SELECT COUNT(*) FROM farmers").fetchone()[0]
    buyers_c = conn.execute("SELECT COUNT(*) FROM buyers").fetchone()[0]
    listings_c = conn.execute("SELECT COUNT(*) FROM listings WHERE status = 'ACTIVE'").fetchone()[0]
    orders_c = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    audits_c = conn.execute("SELECT COUNT(*) FROM audit_logs").fetchone()[0]
    errors_c = conn.execute("SELECT COUNT(*) FROM error_logs").fetchone()[0]
    conn.close()
    return {
        "db_backend": repo.backend_name,
        "users": users_c,
        "farmers": farmers_c,
        "buyers": buyers_c,
        "active_listings": listings_c,
        "orders": orders_c,
        "audit_events": audits_c,
        "error_events": errors_c,
    }


@router.get("/api/admin/users")
def admin_list_users(payload: dict[str, Any] = Depends(get_current_user_payload)) -> list[dict[str, Any]]:
    conn = get_connection()
    rows = [dict(r) for r in conn.execute("SELECT id, phone, name, role, district, state, created_at FROM users ORDER BY id ASC").fetchall()]
    conn.close()
    return rows


@router.put("/api/admin/users/{user_id}/role")
def admin_update_role(
    user_id: int,
    req: RoleUpdateRequest,
    payload: dict[str, Any] = Depends(get_current_user_payload),
) -> dict[str, Any]:
    if payload.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin role required to change user roles.")
    new_role = req.role.lower()
    if new_role not in {"farmer", "buyer", "admin"}:
        raise HTTPException(status_code=400, detail="Role must be farmer, buyer, or admin.")
    conn = get_connection()
    conn.execute("UPDATE users SET role = ? WHERE id = ?", (new_role, user_id))
    conn.commit()
    row = dict(conn.execute("SELECT id, phone, name, role, district, state FROM users WHERE id = ?", (user_id,)).fetchone())
    conn.close()
    record_audit(int(payload["sub"]), payload.get("name", "Admin"), "ROLE_CHANGE", f"user:{user_id}", f"Updated role to {new_role}")
    return row


@router.get("/api/admin/audit-logs")
def admin_audit_logs(payload: dict[str, Any] = Depends(get_current_user_payload)) -> list[dict[str, Any]]:
    conn = get_connection()
    rows = [dict(r) for r in conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT 40").fetchall()]
    conn.close()
    return rows


@router.get("/api/admin/errors")
def admin_error_logs(payload: dict[str, Any] = Depends(get_current_user_payload)) -> list[dict[str, Any]]:
    conn = get_connection()
    rows = [dict(r) for r in conn.execute("SELECT * FROM error_logs ORDER BY id DESC LIMIT 30").fetchall()]
    conn.close()
    return rows
