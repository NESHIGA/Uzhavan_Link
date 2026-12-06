"""Environment-driven configuration for Uzhavan Link AgriOS."""

from __future__ import annotations

import os
from pathlib import Path


def _load_dotenv() -> None:
    """Load key=value pairs from project .env file if present without external dependency."""
    for candidate in (
        Path(__file__).resolve().parent.parent / ".env",
        Path(__file__).resolve().parent / ".env",
    ):
        if candidate.is_file():
            for raw_line in candidate.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                key = key.strip()
                val = val.strip().strip('"').strip("'")
                if key and key not in os.environ and val:
                    os.environ[key] = val


_load_dotenv()


class Settings:
    """Centralized runtime settings read from environment variables."""

    JWT_SECRET: str = os.environ.get(
        "UZHAVAN_JWT_SECRET",
        "uzhavan-link-local-dev-jwt-key-rotate-in-prod-2026",
    )
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = int(os.environ.get("UZHAVAN_JWT_EXPIRE_MINUTES", "1440"))

    MONGODB_URI: str = os.environ.get("MONGODB_URI", "").strip()
    MONGODB_DB_NAME: str = os.environ.get("MONGODB_DB_NAME", "uzhavan_link").strip()

    FIREBASE_API_KEY: str = os.environ.get("FIREBASE_API_KEY", "").strip()
    FIREBASE_AUTH_DOMAIN: str = os.environ.get("FIREBASE_AUTH_DOMAIN", "").strip()
    FIREBASE_PROJECT_ID: str = os.environ.get("FIREBASE_PROJECT_ID", "").strip()
    FIREBASE_STORAGE_BUCKET: str = os.environ.get("FIREBASE_STORAGE_BUCKET", "").strip()
    FIREBASE_MESSAGING_SENDER_ID: str = os.environ.get("FIREBASE_MESSAGING_SENDER_ID", "").strip()
    FIREBASE_APP_ID: str = os.environ.get("FIREBASE_APP_ID", "").strip()
    GOOGLE_APPLICATION_CREDENTIALS: str = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "").strip()

    GOOGLE_MAPS_API_KEY: str = os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()
    DATA_GOV_API_KEY: str = os.environ.get("DATA_GOV_API_KEY", "").strip()
    GEMINI_API_KEY: str = os.environ.get("GEMINI_API_KEY", "").strip()

    @property
    def mongodb_configured(self) -> bool:
        return bool(self.MONGODB_URI)

    @property
    def firebase_web_configured(self) -> bool:
        return bool(self.FIREBASE_API_KEY and self.FIREBASE_AUTH_DOMAIN and self.FIREBASE_PROJECT_ID and self.FIREBASE_APP_ID)

    @property
    def firebase_admin_configured(self) -> bool:
        return bool(self.GOOGLE_APPLICATION_CREDENTIALS and Path(self.GOOGLE_APPLICATION_CREDENTIALS).is_file())

    @property
    def google_maps_configured(self) -> bool:
        return bool(self.GOOGLE_MAPS_API_KEY)

    @property
    def agmarknet_configured(self) -> bool:
        return bool(self.DATA_GOV_API_KEY)

    def public_config(self) -> dict[str, object]:
        return {
            "db_backend": "mongodb" if self.mongodb_configured else "sqlite",
            "firebase_enabled": self.firebase_web_configured and self.firebase_admin_configured,
            "firebase_config": {
                "apiKey": self.FIREBASE_API_KEY,
                "authDomain": self.FIREBASE_AUTH_DOMAIN,
                "projectId": self.FIREBASE_PROJECT_ID,
                "storageBucket": self.FIREBASE_STORAGE_BUCKET,
                "messagingSenderId": self.FIREBASE_MESSAGING_SENDER_ID,
                "appId": self.FIREBASE_APP_ID,
            }
            if self.firebase_web_configured
            else None,
            "google_maps_enabled": self.google_maps_configured,
            "google_maps_api_key": self.GOOGLE_MAPS_API_KEY if self.google_maps_configured else None,
            "agmarknet_live_enabled": self.agmarknet_configured,
        }


settings = Settings()
