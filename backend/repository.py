"""Database repository abstraction supporting SQLite (default) and MongoDB (via MONGODB_URI)."""

from __future__ import annotations

import json
import logging
from typing import Any

from config import settings
from database import get_connection

logger = logging.getLogger("uzhavan_link.repository")

MONGO_COLLECTIONS = [
    "users",
    "farmers",
    "buyers",
    "products",
    "orders",
    "payments",
    "chats",
    "notifications",
    "market_prices",
    "weather",
    "diseases",
    "ai_chat_history",
    "government_schemes",
    "proactive_calls",
    "wishlist",
    "ratings",
    "announcements",
]


class MongoBackend:
    """Drop-in MongoDB repository activated automatically when MONGODB_URI is configured."""

    def __init__(self, uri: str, db_name: str) -> None:
        from pymongo import ASCENDING, DESCENDING, MongoClient

        self.client = MongoClient(uri, serverSelectionTimeoutMS=5000)
        self.db = self.client[db_name]
        # Ensure collections & indexes exist
        self.db["users"].create_index([("phone", ASCENDING)], unique=True)
        self.db["products"].create_index([("crop", ASCENDING), ("status", ASCENDING)])
        self.db["orders"].create_index([("batch_code", ASCENDING)], unique=True)
        self.db["chats"].create_index([("sender_id", ASCENDING), ("receiver_id", ASCENDING), ("created_at", DESCENDING)])
        self.db["notifications"].create_index([("user_id", ASCENDING), ("is_read", ASCENDING)])
        self.db["market_prices"].create_index([("crop", ASCENDING), ("price_date", DESCENDING)])
        self.db["weather"].create_index([("district", ASCENDING)], unique=True)
        self.db["diseases"].create_index([("code", ASCENDING)], unique=True)
        self.db["government_schemes"].create_index([("code", ASCENDING)], unique=True)
        logger.info("Connected to MongoDB database '%s'", db_name)

    def next_id(self, name: str) -> int:
        doc = self.db["counters"].find_one_and_update(
            {"_id": name},
            {"$inc": {"seq": 1}},
            upsert=True,
            return_document=True,
        )
        return int(doc["seq"])

    def find_all(self, collection: str, query: dict[str, Any] | None = None, sort: list[tuple[str, int]] | None = None) -> list[dict[str, Any]]:
        cur = self.db[collection].find(query or {}, {"_id": 0})
        if sort:
            cur = cur.sort(sort)
        return list(cur)

    def find_one(self, collection: str, query: dict[str, Any]) -> dict[str, Any] | None:
        return self.db[collection].find_one(query, {"_id": 0})

    def insert_one(self, collection: str, doc: dict[str, Any]) -> dict[str, Any]:
        payload = dict(doc)
        if "id" not in payload:
            payload["id"] = self.next_id(collection)
        self.db[collection].insert_one(dict(payload))
        return payload

    def update_one(self, collection: str, query: dict[str, Any], updates: dict[str, Any]) -> int:
        res = self.db[collection].update_one(query, {"$set": updates})
        return int(res.modified_count)

    def delete_one(self, collection: str, query: dict[str, Any]) -> int:
        res = self.db[collection].delete_one(query)
        return int(res.deleted_count)


class DataRepository:
    """Unified repository interface switching seamlessly between SQLite and MongoDB."""

    def __init__(self) -> None:
        self.mongo: MongoBackend | None = None
        if settings.mongodb_configured:
            try:
                self.mongo = MongoBackend(settings.MONGODB_URI, settings.MONGODB_DB_NAME)
            except Exception as exc:
                logger.warning("MONGODB_URI set but connection/pymongo failed (%s); falling back to SQLite.", exc)
                self.mongo = None

    @property
    def backend_name(self) -> str:
        return "mongodb" if self.mongo is not None else "sqlite"

    def health_details(self) -> dict[str, Any]:
        if self.mongo is not None:
            return {"db_backend": "mongodb", "collections": MONGO_COLLECTIONS}
        conn = get_connection()
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        conn.close()
        return {"db_backend": "sqlite", "collections_mapped": tables}

    def get_user_by_phone(self, phone: str) -> dict[str, Any] | None:
        if self.mongo is not None:
            return self.mongo.find_one("users", {"phone": phone})
        conn = get_connection()
        row = conn.execute("SELECT * FROM users WHERE phone = ?", (phone,)).fetchone()
        conn.close()
        return self._format_user(dict(row)) if row else None

    def get_user_by_id(self, user_id: int) -> dict[str, Any] | None:
        if self.mongo is not None:
            return self.mongo.find_one("users", {"id": user_id})
        conn = get_connection()
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        conn.close()
        return self._format_user(dict(row)) if row else None

    def create_user(self, user_doc: dict[str, Any]) -> dict[str, Any]:
        if self.mongo is not None:
            return self.mongo.insert_one("users", user_doc)
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO users (
                phone, name, role, email, password_hash, firebase_uid, photo_url,
                village, district, state, lat, lng, farm_size_acres, crop_details,
                experience_years, languages_json, dark_mode, notifications_enabled,
                privacy_public, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_doc["phone"],
                user_doc["name"],
                user_doc["role"],
                user_doc.get("email", ""),
                user_doc["password_hash"],
                user_doc.get("firebase_uid", ""),
                user_doc.get("photo_url", ""),
                user_doc.get("village", "Pollachi"),
                user_doc.get("district", "Coimbatore"),
                user_doc.get("state", "Tamil Nadu"),
                user_doc.get("lat", 10.6609),
                user_doc.get("lng", 77.0048),
                user_doc.get("farm_size_acres", 3.5),
                user_doc.get("crop_details", "Tomato, Onion"),
                user_doc.get("experience_years", 5),
                json.dumps(user_doc.get("languages", ["Tamil", "English"])),
                int(user_doc.get("dark_mode", 0)),
                int(user_doc.get("notifications_enabled", 1)),
                int(user_doc.get("privacy_public", 1)),
                user_doc["created_at"],
            ),
        )
        uid = cur.lastrowid
        conn.commit()
        row = dict(cur.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone())
        conn.close()
        return self._format_user(row)

    def update_user(self, user_id: int, updates: dict[str, Any]) -> dict[str, Any] | None:
        if self.mongo is not None:
            self.mongo.update_one("users", {"id": user_id}, updates)
            return self.get_user_by_id(user_id)
        allowed = {
            "name", "email", "photo_url", "village", "district", "state",
            "lat", "lng", "farm_size_acres", "crop_details", "experience_years",
            "dark_mode", "notifications_enabled", "privacy_public",
        }
        fields: list[str] = []
        values: list[Any] = []
        for k, v in updates.items():
            if k == "languages":
                fields.append("languages_json = ?")
                values.append(json.dumps(v))
            elif k in allowed:
                fields.append(f"{k} = ?")
                values.append(int(v) if isinstance(v, bool) else v)
        if not fields:
            return self.get_user_by_id(user_id)
        values.append(user_id)
        conn = get_connection()
        conn.execute(f"UPDATE users SET {', '.join(fields)} WHERE id = ?", values)
        conn.commit()
        conn.close()
        return self.get_user_by_id(user_id)

    @staticmethod
    def _format_user(row: dict[str, Any]) -> dict[str, Any]:
        row.pop("password_hash", None)
        if "languages_json" in row:
            try:
                row["languages"] = json.loads(row.pop("languages_json"))
            except Exception:
                row["languages"] = ["English"]
        row["dark_mode"] = bool(row.get("dark_mode", 0))
        row["notifications_enabled"] = bool(row.get("notifications_enabled", 1))
        row["privacy_public"] = bool(row.get("privacy_public", 1))
        return row


repo = DataRepository()
