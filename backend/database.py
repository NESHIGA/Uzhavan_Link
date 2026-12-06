"""SQLite database initialization, schema, and realistic Indian AgriOS seed data."""

from __future__ import annotations

import json
import math
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parent / "uzhavan_link.db"


def get_connection() -> sqlite3.Connection:
    """Return a SQLite connection with row factory enabled."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def compute_trust_score(
    on_time_rate: float,
    avg_rating: float,
    quality_consistency: float,
    dispute_free_rate: float,
    repeat_buyers: int,
    completed_orders: int,
) -> tuple[int, str]:
    """Compute a 0-100 AI Farmer Trust Score and badge tier."""
    rating_pct = (avg_rating / 5.0) * 100.0
    volume_bonus = min(100.0, (completed_orders * 2.5) + (repeat_buyers * 4.0))
    raw = (
        0.28 * on_time_rate
        + 0.25 * rating_pct
        + 0.22 * quality_consistency
        + 0.15 * dispute_free_rate
        + 0.10 * volume_bonus
    )
    score = max(0, min(100, round(raw)))
    if score >= 93:
        tier = "Platinum Trusted"
    elif score >= 85:
        tier = "Gold Trusted"
    elif score >= 70:
        tier = "Verified Farmer"
    else:
        tier = "New Onboarding"
    return score, tier


def _ensure_column(cur: sqlite3.Cursor, table: str, column: str, col_def: str) -> None:
    """Safely add a column to an existing SQLite table if missing."""
    cols = {r[1] for r in cur.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        cur.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}")


def init_db() -> None:
    """Create tables, migrations, indexes, and seed initial data if empty."""
    from security import hash_password

    conn = get_connection()
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phone TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'farmer',
            email TEXT NOT NULL DEFAULT '',
            password_hash TEXT NOT NULL,
            firebase_uid TEXT DEFAULT '',
            photo_url TEXT DEFAULT '',
            village TEXT DEFAULT 'Pollachi',
            district TEXT DEFAULT 'Coimbatore',
            state TEXT DEFAULT 'Tamil Nadu',
            lat REAL DEFAULT 10.6609,
            lng REAL DEFAULT 77.0048,
            farm_size_acres REAL DEFAULT 3.5,
            crop_details TEXT DEFAULT 'Tomato, Onion, Banana',
            experience_years INTEGER DEFAULT 12,
            languages_json TEXT DEFAULT '["Tamil", "English"]',
            dark_mode INTEGER NOT NULL DEFAULT 0,
            notifications_enabled INTEGER NOT NULL DEFAULT 1,
            privacy_public INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS farmers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            village TEXT NOT NULL,
            district TEXT NOT NULL,
            state TEXT NOT NULL,
            lat REAL NOT NULL,
            lng REAL NOT NULL,
            phone TEXT NOT NULL,
            phone_type TEXT NOT NULL,
            preferred_language TEXT NOT NULL,
            soil_type TEXT NOT NULL,
            farm_size_acres REAL NOT NULL,
            on_time_rate REAL NOT NULL,
            avg_rating REAL NOT NULL,
            completed_orders INTEGER NOT NULL,
            repeat_buyers INTEGER NOT NULL,
            quality_consistency REAL NOT NULL,
            dispute_free_rate REAL NOT NULL,
            trust_score INTEGER NOT NULL,
            trust_tier TEXT NOT NULL,
            weather_risk TEXT NOT NULL,
            seasonal_yields_json TEXT NOT NULL,
            crop_history_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS buyers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            district TEXT NOT NULL,
            state TEXT NOT NULL,
            lat REAL NOT NULL,
            lng REAL NOT NULL,
            verified INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS listings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            farmer_id INTEGER NOT NULL,
            crop TEXT NOT NULL,
            variety TEXT NOT NULL,
            quantity_kg REAL NOT NULL,
            remaining_kg REAL NOT NULL,
            grade TEXT NOT NULL,
            asking_price REAL NOT NULL,
            fair_price_min REAL NOT NULL,
            fair_price_modal REAL NOT NULL,
            fair_price_max REAL NOT NULL,
            district TEXT NOT NULL,
            harvest_date TEXT NOT NULL,
            channel TEXT NOT NULL,
            language TEXT NOT NULL,
            voice_transcript TEXT,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            created_at TEXT NOT NULL,
            FOREIGN KEY (farmer_id) REFERENCES farmers(id)
        );

        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_code TEXT UNIQUE NOT NULL,
            buyer_id INTEGER NOT NULL,
            crop TEXT NOT NULL,
            total_quantity_kg REAL NOT NULL,
            agreed_price_per_kg REAL NOT NULL,
            total_amount REAL NOT NULL,
            escrow_status TEXT NOT NULL,
            is_aggregated INTEGER NOT NULL DEFAULT 0,
            items_json TEXT NOT NULL,
            transport_km REAL NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (buyer_id) REFERENCES buyers(id)
        );

        CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            batch_code TEXT NOT NULL,
            buyer_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            method TEXT NOT NULL,
            status TEXT NOT NULL,
            transaction_ref TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS chats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender_id INTEGER NOT NULL,
            receiver_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            image_url TEXT DEFAULT '',
            seen INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL DEFAULT 1,
            category TEXT NOT NULL,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            is_read INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS weather_cache (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            district TEXT UNIQUE NOT NULL,
            lat REAL NOT NULL,
            lng REAL NOT NULL,
            payload_json TEXT NOT NULL,
            fetched_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS diseases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            crop TEXT NOT NULL,
            severity TEXT NOT NULL,
            description TEXT NOT NULL,
            organic_treatment TEXT NOT NULL,
            chemical_treatment TEXT NOT NULL,
            prevention_tips TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS ai_chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL DEFAULT 1,
            language TEXT NOT NULL,
            user_message TEXT NOT NULL,
            assistant_reply TEXT NOT NULL,
            intent TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS wishlist (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            listing_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(user_id, listing_id)
        );

        CREATE TABLE IF NOT EXISTS ratings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            buyer_id INTEGER NOT NULL,
            farmer_id INTEGER NOT NULL,
            stars INTEGER NOT NULL,
            review TEXT DEFAULT '',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS announcements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            category TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS proactive_calls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            farmer_id INTEGER NOT NULL,
            trigger_type TEXT NOT NULL,
            language TEXT NOT NULL,
            title TEXT NOT NULL,
            message_native TEXT NOT NULL,
            message_en TEXT NOT NULL,
            status TEXT NOT NULL,
            farmer_action TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (farmer_id) REFERENCES farmers(id)
        );

        CREATE TABLE IF NOT EXISTS mandi_prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            crop TEXT NOT NULL,
            mandi_name TEXT NOT NULL,
            district TEXT NOT NULL,
            state TEXT NOT NULL,
            price_date TEXT NOT NULL,
            min_price REAL NOT NULL,
            modal_price REAL NOT NULL,
            max_price REAL NOT NULL,
            arrivals_tonnes REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS schemes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            benefit_summary TEXT NOT NULL,
            max_land_acres REAL,
            eligibility_notes TEXT NOT NULL,
            steps_json TEXT NOT NULL,
            helpline TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL DEFAULT 0,
            actor TEXT NOT NULL,
            action TEXT NOT NULL,
            resource TEXT NOT NULL,
            details TEXT DEFAULT '',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS error_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            path TEXT NOT NULL,
            method TEXT NOT NULL,
            error_type TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """
    )

    # Non-destructive column upgrades for existing databases
    _ensure_column(cur, "listings", "category", "TEXT DEFAULT 'Vegetables'")
    _ensure_column(cur, "listings", "image_url", "TEXT DEFAULT ''")
    _ensure_column(cur, "listings", "description", "TEXT DEFAULT ''")
    _ensure_column(cur, "orders", "payment_status", "TEXT DEFAULT 'ESCROW_LOCKED'")
    _ensure_column(cur, "orders", "payment_method", "TEXT DEFAULT 'UPI_ESCROW'")
    _ensure_column(cur, "orders", "cancelled_reason", "TEXT DEFAULT ''")
    _ensure_column(cur, "orders", "updated_at", "TEXT DEFAULT ''")
    _ensure_column(cur, "farmers", "user_id", "INTEGER DEFAULT 1")
    _ensure_column(cur, "buyers", "user_id", "INTEGER DEFAULT 2")

    # Performance Indexes
    cur.executescript(
        """
        CREATE INDEX IF NOT EXISTS idx_listings_crop_status ON listings(crop, status);
        CREATE INDEX IF NOT EXISTS idx_listings_district ON listings(district);
        CREATE INDEX IF NOT EXISTS idx_orders_buyer ON orders(buyer_id);
        CREATE INDEX IF NOT EXISTS idx_chats_pair ON chats(sender_id, receiver_id);
        CREATE INDEX IF NOT EXISTS idx_notif_user ON notifications(user_id, is_read);
        CREATE INDEX IF NOT EXISTS idx_mandi_crop_date ON mandi_prices(crop, price_date);
        """
    )

    farmer_count = cur.execute("SELECT COUNT(*) FROM farmers").fetchone()[0]
    if farmer_count == 0:
        _seed_all(cur)

    _seed_new_collections(cur, hash_password)

    conn.commit()
    conn.close()


def _seed_new_collections(cur: sqlite3.Cursor, hash_fn: Any) -> None:
    """Seed users, diseases, notifications, chats, payments, and announcements if empty."""
    now = datetime.now().isoformat(timespec="seconds")
    if cur.execute("SELECT COUNT(*) FROM users WHERE phone = '9876599999'").fetchone()[0] == 0:
        pw_farmer = hash_fn("Farmer@2026")
        pw_buyer = hash_fn("Buyer@2026")
        pw_admin = hash_fn("Admin@2026")
        cur.executemany(
            """
            INSERT OR IGNORE INTO users (
                phone, name, role, email, password_hash, village, district, state,
                lat, lng, farm_size_acres, crop_details, experience_years, languages_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    "9876543210",
                    "Muthuvel Palanisamy",
                    "farmer",
                    "muthuvel@uzhavanlink.in",
                    pw_farmer,
                    "Pollachi",
                    "Coimbatore",
                    "Tamil Nadu",
                    10.6609,
                    77.0048,
                    3.5,
                    "Tomato (Nadu), Onion, Nendran Banana",
                    14,
                    json.dumps(["Tamil", "English"]),
                    now,
                ),
                (
                    "9876500001",
                    "Nilgiris Fresh Mart",
                    "buyer",
                    "procurement@nilgirisfresh.in",
                    pw_buyer,
                    "RS Puram",
                    "Coimbatore",
                    "Tamil Nadu",
                    11.0168,
                    76.9558,
                    0.0,
                    "Bulk Fresh Produce Procurement",
                    10,
                    json.dumps(["English", "Tamil"]),
                    now,
                ),
                (
                    "9876599999",
                    "AgriOS Operations Admin",
                    "admin",
                    "ops@uzhavanlink.in",
                    pw_admin,
                    "Guindy",
                    "Chennai",
                    "Tamil Nadu",
                    13.0827,
                    80.2707,
                    0.0,
                    "Platform Governance & Monitoring",
                    8,
                    json.dumps(["Tamil", "English", "Hindi"]),
                    now,
                ),
            ],
        )

    if cur.execute("SELECT COUNT(*) FROM diseases").fetchone()[0] == 0:
        cur.executemany(
            """
            INSERT INTO diseases (code, name, crop, severity, description, organic_treatment, chemical_treatment, prevention_tips)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    "early_blight",
                    "Early Blight (Alternaria solani)",
                    "Tomato",
                    "Moderate-High",
                    "Fungal infection causing concentric dark brown bullseye spots with yellow halos on older leaves.",
                    "Spray Neem oil (3 ml/L) + Trichoderma viride bio-fungicide every 7 days.",
                    "Apply Mancozeb 75% WP (2 g/L) or Azoxystrobin (1 ml/L) in early morning.",
                    "Use drip irrigation instead of overhead watering; rotate crops every 2 seasons.",
                ),
                (
                    "powdery_mildew",
                    "Powdery Mildew (Leveillula taurica)",
                    "Tomato / Chili",
                    "Moderate",
                    "White talcum-like fungal patches covering leaf surfaces and reducing photosynthesis.",
                    "Spray wettable Sulfur (2 g/L) or diluted buttermilk/potassium bicarbonate.",
                    "Apply Hexaconazole 5% EC (1 ml/L) at 10-day intervals.",
                    "Maintain plant spacing for airflow and avoid excess nitrogen fertilizer.",
                ),
                (
                    "chlorosis_curl",
                    "Leaf Curl Virus / Nutrient Chlorosis",
                    "Tomato / Chili",
                    "High",
                    "Upward leaf curling, interveinal yellowing, and stunted shoots spread by whiteflies.",
                    "Install 12 yellow sticky traps/acre and spray Neem Seed Kernel Extract (5%).",
                    "Apply Imidacloprid 17.8% SL (0.5 ml/L) strictly for whitefly vector control.",
                    "Use insect-proof nursery nets and remove severely infected plants early.",
                ),
                (
                    "healthy",
                    "Healthy Crop Canopy",
                    "All Crops",
                    "None",
                    "Strong chlorophyll balance, uniform leaf turgor, and no fungal or viral lesions.",
                    "Continue balanced NPK fertigation and preventive Panchagavya every 15 days.",
                    "No chemical spray required.",
                    "Continue weekly morning leaf inspection and soil moisture checks.",
                ),
            ],
        )

    if cur.execute("SELECT COUNT(*) FROM notifications").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO notifications (user_id, category, title, body, is_read, created_at) VALUES (?, ?, ?, ?, 0, ?)",
            [
                (1, "WEATHER", "Rain Watch in Pollachi", "Check live 7-day Open-Meteo rainfall forecast before harvesting ripe tomatoes.", now),
                (1, "PRICE", "Mandi Rate Update", "Coimbatore & Koyambedu tomato rates updated. Review 7-day forecast before dispatch.", now),
                (1, "ORDER", "Escrow Batch UZL-2026-0481", "Nilgiris Fresh Mart funded ₹11,750 in Escrow for 500 kg Tomato.", now),
                (1, "SCHEME", "PM-KISAN & Drip Subsidy", "Your 3.5-acre profile qualifies for 100% micro-irrigation subsidy.", now),
            ],
        )

    if cur.execute("SELECT COUNT(*) FROM chats").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO chats (sender_id, receiver_id, message, image_url, seen, created_at) VALUES (?, ?, ?, '', ?, ?)",
            [
                (2, 1, "Vanakkam Muthuvel! We need 260 kg Grade A Tomatoes tomorrow morning.", 1, now),
                (1, 2, "Vanakkam! Harvested fresh this morning in Pollachi. Ready for QC pickup at 6:30 AM.", 0, now),
            ],
        )

    if cur.execute("SELECT COUNT(*) FROM payments").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO payments (order_id, batch_code, buyer_id, amount, method, status, transaction_ref, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (1, "UZL-2026-0481", 1, 11750.0, "UPI_ESCROW", "ESCROW_LOCKED", "TXN-UZL-88412", now),
                (2, "UZL-2026-0479", 2, 37800.0, "UPI_DIRECT", "RELEASED", "UPI-UZL-77109", now),
            ],
        )

    if cur.execute("SELECT COUNT(*) FROM announcements").fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO announcements (title, body, category, created_at) VALUES (?, ?, ?, ?)",
            [
                ("Direct Farm-to-Kitchen Corridor Open", "Coimbatore–Erode aggregated cold-chain pickup runs daily at 6:00 AM.", "Logistics", now),
                ("Zero-Fee Escrow for Gold & Platinum Farmers", "Farmers with Trust Score 85+ pay 0% platform escrow settlement fee.", "Trust Benefit", now),
            ],
        )


def _seed_all(cur: sqlite3.Cursor) -> None:
    """Populate realistic seed records across all AgriOS tables."""
    farmers_raw = [
        {
            "name": "Muthuvel Palanisamy",
            "village": "Pollachi",
            "district": "Coimbatore",
            "state": "Tamil Nadu",
            "lat": 10.6609,
            "lng": 77.0048,
            "phone": "+91 98422 11409",
            "phone_type": "feature_phone",
            "preferred_language": "Tamil",
            "soil_type": "Red Loamy",
            "farm_size_acres": 3.5,
            "on_time_rate": 98.0,
            "avg_rating": 4.9,
            "completed_orders": 42,
            "repeat_buyers": 14,
            "quality_consistency": 96.0,
            "dispute_free_rate": 99.0,
            "weather_risk": "Moderate Rain Watch (48h)",
            "seasonal_yields": [
                {"season": "Kharif 2024", "crop": "Tomato", "yield_kg": 4800, "revenue": 115200},
                {"season": "Rabi 2024", "crop": "Onion", "yield_kg": 3900, "revenue": 124800},
                {"season": "Zaid 2025", "crop": "Tomato", "yield_kg": 5200, "revenue": 135200},
            ],
            "crop_history": ["Tomato (Nadu)", "Small Onion", "Coconut Intercrop"],
        },
        {
            "name": "Lakshmi Narayanan",
            "village": "Gobichettipalayam",
            "district": "Erode",
            "state": "Tamil Nadu",
            "lat": 11.4548,
            "lng": 77.4422,
            "phone": "+91 94431 87230",
            "phone_type": "smartphone",
            "preferred_language": "Tamil",
            "soil_type": "Alluvial Clay Loam",
            "farm_size_acres": 4.2,
            "on_time_rate": 95.0,
            "avg_rating": 4.8,
            "completed_orders": 36,
            "repeat_buyers": 11,
            "quality_consistency": 94.0,
            "dispute_free_rate": 97.0,
            "weather_risk": "Clear Skies - Optimal Harvest",
            "seasonal_yields": [
                {"season": "Kharif 2024", "crop": "Turmeric", "yield_kg": 3100, "revenue": 372000},
                {"season": "Rabi 2024", "crop": "Tomato", "yield_kg": 4300, "revenue": 103200},
                {"season": "Zaid 2025", "crop": "Banana", "yield_kg": 6100, "revenue": 183000},
            ],
            "crop_history": ["Erode Turmeric", "Tomato", "Cavendish Banana"],
        },
        {
            "name": "Selvamani Karuppusamy",
            "village": "Oddanchatram",
            "district": "Dindigul",
            "state": "Tamil Nadu",
            "lat": 10.4833,
            "lng": 77.7500,
            "phone": "+91 97894 55312",
            "phone_type": "feature_phone",
            "preferred_language": "Tamil",
            "soil_type": "Black Cotton Soil",
            "farm_size_acres": 2.8,
            "on_time_rate": 92.0,
            "avg_rating": 4.7,
            "completed_orders": 29,
            "repeat_buyers": 9,
            "quality_consistency": 91.0,
            "dispute_free_rate": 96.0,
            "weather_risk": "High Heat Advisory (>36°C)",
            "seasonal_yields": [
                {"season": "Kharif 2024", "crop": "Chili", "yield_kg": 1800, "revenue": 189000},
                {"season": "Rabi 2024", "crop": "Tomato", "yield_kg": 3700, "revenue": 88800},
                {"season": "Zaid 2025", "crop": "Onion", "yield_kg": 3400, "revenue": 108800},
            ],
            "crop_history": ["Guntur Chili", "Tomato", "Bellary Onion"],
        },
        {
            "name": "Rameshwar Deshmukh",
            "village": "Niphad",
            "district": "Nashik",
            "state": "Maharashtra",
            "lat": 20.0772,
            "lng": 74.1114,
            "phone": "+91 98230 64112",
            "phone_type": "feature_phone",
            "preferred_language": "Marathi",
            "soil_type": "Basaltic Black Soil",
            "farm_size_acres": 5.0,
            "on_time_rate": 96.0,
            "avg_rating": 4.85,
            "completed_orders": 38,
            "repeat_buyers": 12,
            "quality_consistency": 95.0,
            "dispute_free_rate": 98.0,
            "weather_risk": "Dry & Breezy - Good Storage",
            "seasonal_yields": [
                {"season": "Kharif 2024", "crop": "Onion", "yield_kg": 8200, "revenue": 246000},
                {"season": "Rabi 2024", "crop": "Tomato", "yield_kg": 5400, "revenue": 129600},
                {"season": "Zaid 2025", "crop": "Onion", "yield_kg": 8900, "revenue": 284800},
            ],
            "crop_history": ["Nashik Red Onion", "Hybrid Tomato", "Grapes"],
        },
        {
            "name": "Venkateswara Rao",
            "village": "Tenali",
            "district": "Guntur",
            "state": "Andhra Pradesh",
            "lat": 16.2428,
            "lng": 80.6400,
            "phone": "+91 94401 33981",
            "phone_type": "smartphone",
            "preferred_language": "Telugu",
            "soil_type": "Deltaic Alluvial",
            "farm_size_acres": 4.6,
            "on_time_rate": 94.0,
            "avg_rating": 4.75,
            "completed_orders": 31,
            "repeat_buyers": 10,
            "quality_consistency": 93.0,
            "dispute_free_rate": 97.0,
            "weather_risk": "Coastal Humidity Alert",
            "seasonal_yields": [
                {"season": "Kharif 2024", "crop": "Paddy", "yield_kg": 6800, "revenue": 156400},
                {"season": "Rabi 2024", "crop": "Chili", "yield_kg": 2400, "revenue": 264000},
                {"season": "Zaid 2025", "crop": "Chili", "yield_kg": 2600, "revenue": 291200},
            ],
            "crop_history": ["Teja Chili", "BPT Paddy", "Black Gram"],
        },
        {
            "name": "Harpreet Singh Gill",
            "village": "Jagraon",
            "district": "Ludhiana",
            "state": "Punjab",
            "lat": 30.7885,
            "lng": 75.4732,
            "phone": "+91 98140 77219",
            "phone_type": "smartphone",
            "preferred_language": "Punjabi",
            "soil_type": "Fertile Indo-Gangetic",
            "farm_size_acres": 7.5,
            "on_time_rate": 97.0,
            "avg_rating": 4.9,
            "completed_orders": 44,
            "repeat_buyers": 16,
            "quality_consistency": 96.0,
            "dispute_free_rate": 99.0,
            "weather_risk": "Clear Skies",
            "seasonal_yields": [
                {"season": "Kharif 2024", "crop": "Paddy", "yield_kg": 11500, "revenue": 276000},
                {"season": "Rabi 2024", "crop": "Potato", "yield_kg": 14000, "revenue": 252000},
                {"season": "Zaid 2025", "crop": "Potato", "yield_kg": 13500, "revenue": 256500},
            ],
            "crop_history": ["Basmati Paddy", "Kufri Jyoti Potato", "Wheat"],
        },
    ]

    for f in farmers_raw:
        score, tier = compute_trust_score(
            f["on_time_rate"],
            f["avg_rating"],
            f["quality_consistency"],
            f["dispute_free_rate"],
            f["repeat_buyers"],
            f["completed_orders"],
        )
        cur.execute(
            """
            INSERT INTO farmers (
                name, village, district, state, lat, lng, phone, phone_type,
                preferred_language, soil_type, farm_size_acres, on_time_rate,
                avg_rating, completed_orders, repeat_buyers, quality_consistency,
                dispute_free_rate, trust_score, trust_tier, weather_risk,
                seasonal_yields_json, crop_history_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f["name"], f["village"], f["district"], f["state"], f["lat"], f["lng"],
                f["phone"], f["phone_type"], f["preferred_language"], f["soil_type"],
                f["farm_size_acres"], f["on_time_rate"], f["avg_rating"],
                f["completed_orders"], f["repeat_buyers"], f["quality_consistency"],
                f["dispute_free_rate"], score, tier, f["weather_risk"],
                json.dumps(f["seasonal_yields"]), json.dumps(f["crop_history"]),
            ),
        )

    buyers_raw = [
        ("Nilgiris Fresh Mart", "Supermarket Chain", "Coimbatore", "Tamil Nadu", 11.0168, 76.9558, 1),
        ("Saravana Bhavan Central Kitchen", "Hospitality & Hotels", "Chennai", "Tamil Nadu", 13.0827, 80.2707, 1),
        ("Kovai Organic Foods Pvt Ltd", "Food Processor", "Erode", "Tamil Nadu", 11.3410, 77.7172, 1),
        ("Deccan Spice Exports", "Bulk Exporter", "Guntur", "Andhra Pradesh", 16.3067, 80.4365, 1),
    ]
    cur.executemany(
        "INSERT INTO buyers (name, category, district, state, lat, lng, verified) VALUES (?, ?, ?, ?, ?, ?, ?)",
        buyers_raw,
    )

    now = datetime.now()
    today_str = now.strftime("%Y-%m-%d")
    listings_raw = [
        (1, "Tomato", "Nadu Hybrid", 260.0, 260.0, "A", 24.0, 21.0, 23.5, 26.0, "Coimbatore", today_str, "ivr", "Tamil", "என் தோட்டத்தில் 260 கிலோ முதல் தரம் நாட்டு தக்காளி தயாராக உள்ளது"),
        (2, "Tomato", "PKM-1", 320.0, 320.0, "A", 23.5, 21.0, 23.5, 26.0, "Erode", today_str, "app", "Tamil", "320 kg Grade A PKM-1 tomatoes harvested this morning"),
        (3, "Tomato", "Roma Fresh", 210.0, 210.0, "B", 20.5, 18.5, 20.5, 22.5, "Dindigul", today_str, "ivr", "Tamil", "ஒட்டன்சத்திரம் அருகே 210 கிலோ பி தரம் தக்காளி உள்ளது"),
        (4, "Onion", "Nashik Red", 950.0, 950.0, "A", 31.0, 28.0, 30.5, 33.5, "Nashik", today_str, "ivr", "Marathi", "माझ्याकडे ९५० किलो अ दर्जाचा लाल कांदा विक्रीसाठी तयार आहे"),
        (2, "Turmeric", "Erode Finger", 450.0, 450.0, "A", 128.0, 118.0, 125.0, 134.0, "Erode", today_str, "app", "Tamil", None),
        (5, "Chili", "Guntur Teja", 400.0, 400.0, "A", 118.0, 110.0, 116.0, 124.0, "Guntur", today_str, "app", "Telugu", "నా వద్ద 400 కిలోల ఎ గ్రేడ్ గుంటూరు తేజ మిరప ఉంది"),
        (6, "Potato", "Kufri Jyoti", 1200.0, 1200.0, "A", 19.5, 17.5, 19.0, 21.5, "Ludhiana", today_str, "app", "Punjabi", None),
        (1, "Banana", "Nendran", 380.0, 380.0, "A", 36.0, 32.0, 35.0, 39.0, "Coimbatore", today_str, "ivr", "Tamil", "பொள்ளாச்சியில் 380 கிலோ நேந்திரன் வாழைக்காய் தயாராக உள்ளது"),
    ]
    for idx, row in enumerate(listings_raw):
        created = (now - timedelta(hours=idx * 2)).isoformat(timespec="seconds")
        cur.execute(
            """
            INSERT INTO listings (
                farmer_id, crop, variety, quantity_kg, remaining_kg, grade,
                asking_price, fair_price_min, fair_price_modal, fair_price_max,
                district, harvest_date, channel, language, voice_transcript, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', ?)
            """,
            (*row, created),
        )

    orders_raw = [
        (
            "UZL-2026-0481",
            1,
            "Tomato",
            500.0,
            23.5,
            11750.0,
            "ESCROW_FUNDED",
            1,
            json.dumps([
                {"farmer_id": 1, "farmer_name": "Muthuvel Palanisamy", "district": "Coimbatore", "qty_kg": 240, "trust_score": 97},
                {"farmer_id": 2, "farmer_name": "Lakshmi Narayanan", "district": "Erode", "qty_kg": 260, "trust_score": 95},
            ]),
            46.4,
            (now - timedelta(hours=4)).isoformat(timespec="seconds"),
        ),
        (
            "UZL-2026-0479",
            2,
            "Turmeric",
            300.0,
            126.0,
            37800.0,
            "UPI_RELEASED",
            0,
            json.dumps([
                {"farmer_id": 2, "farmer_name": "Lakshmi Narayanan", "district": "Erode", "qty_kg": 300, "trust_score": 95},
            ]),
            395.0,
            (now - timedelta(days=2)).isoformat(timespec="seconds"),
        ),
    ]
    cur.executemany(
        """
        INSERT INTO orders (
            batch_code, buyer_id, crop, total_quantity_kg, agreed_price_per_kg,
            total_amount, escrow_status, is_aggregated, items_json, transport_km, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        orders_raw,
    )

    calls_raw = [
        (
            1,
            "WEATHER_ALERT",
            "Tamil",
            "Heavy Rain Alert — Harvest Tomatoes Today",
            "வணக்கம் முத்துவேல்! நாளை பொள்ளாச்சியில் கனமழை பெய்ய வாய்ப்புள்ளது. உங்கள் பழுத்த தக்காளியை இன்றே அறுவடை செய்யுங்கள்.",
            "Hello Muthuvel! Heavy rain is forecast in Pollachi tomorrow. Harvest your ripe tomatoes today to avoid spoilage.",
            "COMPLETED",
            "Farmer pressed 1 to schedule early morning pickup",
            (now - timedelta(minutes=42)).isoformat(timespec="seconds"),
        ),
        (
            4,
            "PRICE_SPIKE",
            "Marathi",
            "Onion Price Surge (+14%) in Pune & Mumbai Mandis",
            "नमस्कार रामेश्वरजी! नाशिक आणि पुणे बाजारात कांद्याचा भाव ₹३३/किलो पर्यंत वाढला आहे. आज विक्रीसाठी उत्तम वेळ आहे.",
            "Hello Rameshwar! Onion prices jumped to ₹33/kg in Nashik and Pune mandis. Optimal window to sell today.",
            "COMPLETED",
            "Farmer listed 950 kg Grade A Red Onion via IVR",
            (now - timedelta(hours=3)).isoformat(timespec="seconds"),
        ),
        (
            3,
            "BUYER_DEMAND",
            "Tamil",
            "Nearby Bulk Buyer Match (18 km away)",
            "வணக்கம் செல்வமணி! 18 கி.மீ தொலைவில் உள்ள கோவை சூப்பர்மார்க்கெட் 500 கிலோ தக்காளி கோரியுள்ளது. இணைக்க 1 அழுத்தவும்.",
            "Hello Selvamani! A Coimbatore supermarket 18 km away needs 500 kg tomatoes. Press 1 to join smart aggregation.",
            "ANSWERED",
            "Joined Smart Order Aggregation pool",
            (now - timedelta(hours=5)).isoformat(timespec="seconds"),
        ),
    ]
    cur.executemany(
        """
        INSERT INTO proactive_calls (
            farmer_id, trigger_type, language, title, message_native,
            message_en, status, farmer_action, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        calls_raw,
    )

    # Seed 14-day mandi prices for major crops
    crop_bases = [
        ("Tomato", "Koyambedu Mandi", "Chennai", "Tamil Nadu", 22.0, 145.0),
        ("Tomato", "Oddanchatram Market", "Dindigul", "Tamil Nadu", 21.5, 190.0),
        ("Onion", "Lasalgaon Mandi", "Nashik", "Maharashtra", 29.0, 620.0),
        ("Turmeric", "Erode Turmeric Market", "Erode", "Tamil Nadu", 122.0, 88.0),
        ("Chili", "Guntur Mirchi Yard", "Guntur", "Andhra Pradesh", 114.0, 210.0),
        ("Potato", "Ludhiana Sabzi Mandi", "Ludhiana", "Punjab", 18.0, 340.0),
        ("Banana", "Pollachi Market", "Coimbatore", "Tamil Nadu", 34.0, 115.0),
        ("Paddy", "Tenali Agri Market", "Guntur", "Andhra Pradesh", 23.0, 410.0),
    ]
    mandi_rows = []
    for crop, mandi, dist, state, base, arr in crop_bases:
        for d in range(13, -1, -1):
            dt = (now - timedelta(days=d)).strftime("%Y-%m-%d")
            wave = math.sin((14 - d) * 0.6) * (base * 0.06)
            trend = (14 - d) * (base * 0.006)
            modal = round(base + wave + trend, 2)
            mn = round(modal * 0.88, 2)
            mx = round(modal * 1.12, 2)
            mandi_rows.append((crop, mandi, dist, state, dt, mn, modal, mx, round(arr + wave * 3, 1)))

    cur.executemany(
        """
        INSERT INTO mandi_prices (
            crop, mandi_name, district, state, price_date, min_price, modal_price, max_price, arrivals_tonnes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        mandi_rows,
    )

    schemes_raw = [
        (
            "PM-KISAN",
            "PM-KISAN Samman Nidhi",
            "Direct Income Support",
            "₹6,000/year in three ₹2,000 installments directly to Aadhaar-linked bank account.",
            None,
            "All landholding farmer families with cultivable land records.",
            json.dumps([
                "Verify Aadhaar and land record (Patta/Chitta/7-12) linkage.",
                "Complete e-KYC via Uzhavan Link Voice Helper or nearest CSC.",
                "Track installment status via IVR menu option 5.",
            ]),
            "155261",
        ),
        (
            "PMFBY",
            "Pradhan Mantri Fasal Bima Yojana",
            "Crop Weather Insurance",
            "Covers pre-sowing to post-harvest losses due to unseasonal rain, drought, or pest attack (1.5%–2% farmer premium).",
            None,
            "Both loanee and non-loanee farmers growing notified crops in notified blocks.",
            json.dumps([
                "Select insured crop and season (Kharif/Rabi).",
                "Upload sowing certificate or record via voice confirmation.",
                "Report weather damage within 72 hours using Uzhavan Link SOS.",
            ]),
            "14447",
        ),
        (
            "PM-KUSUM",
            "PM-KUSUM Solar Pump Subsidy",
            "Irrigation & Clean Energy",
            "Up to 60%–70% government subsidy for standalone solar agricultural water pumps (3 HP to 7.5 HP).",
            10.0,
            "Individual farmers, FPOs, or water user associations with valid irrigation source.",
            json.dumps([
                "Confirm pump HP requirement and borewell/open-well details.",
                "Apply through state agriculture engineering portal with land map.",
                "Pay 30%–40% farmer share (eligible for KCC/NABARD loan).",
            ]),
            "1800-180-3333",
        ),
        (
            "TN-MICRO-IRR",
            "Micro-Irrigation Drip & Sprinkler Subsidy",
            "Water Efficiency",
            "100% subsidy for Small & Marginal farmers (<5 acres) and 75% subsidy for other farmers.",
            5.0,
            "Small & marginal farmers owning up to 5 acres with verified water source.",
            json.dumps([
                "Keep Aadhaar, Chitta, Adangal, and soil/water test summary ready.",
                "Choose empanelled drip vendor via Agriculture Engineering Dept.",
                "Geo-tagged verification completes subsidy disbursement.",
            ]),
            "1800-425-1551",
        ),
        (
            "KCC",
            "Kisan Credit Card (4% Interest Crop Loan)",
            "Low-Interest Credit",
            "Collateral-free short-term crop credit up to ₹1.6 lakh at effective 4% annual interest on prompt repayment.",
            None,
            "All cultivating farmers, tenant farmers, and SHG/FPO members.",
            json.dumps([
                "Use Uzhavan Link Trust Score Report (90+ Gold/Platinum) as digital proof.",
                "Submit Aadhaar, land/lease document, and 2 photos at rural bank branch.",
                "Receive RuPay KCC card within 14 days.",
            ]),
            "1800-11-5526",
        ),
    ]
    cur.executemany(
        """
        INSERT INTO schemes (
            code, name, category, benefit_summary, max_land_acres,
            eligibility_notes, steps_json, helpline
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        schemes_raw,
    )
