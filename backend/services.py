"""External services & real-time hubs: Open-Meteo Weather, AGMARKNET adapter, WebSocket Chat."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

import httpx
from fastapi import WebSocket

from config import settings
from database import get_connection

logger = logging.getLogger("uzhavan_link.services")

DISTRICT_COORDS: dict[str, tuple[float, float]] = {
    "Coimbatore": (10.6609, 77.0048),
    "Pollachi": (10.6609, 77.0048),
    "Erode": (11.3410, 77.7172),
    "Dindigul": (10.3624, 77.9695),
    "Chennai": (13.0827, 80.2707),
    "Nashik": (19.9975, 73.7898),
    "Guntur": (16.3067, 80.4365),
    "Ludhiana": (30.9010, 75.8573),
    "Madurai": (9.9252, 78.1198),
}

WMO_LABELS: dict[int, str] = {
    0: "Clear Sky",
    1: "Mainly Clear",
    2: "Partly Cloudy",
    3: "Overcast",
    45: "Foggy",
    51: "Light Drizzle",
    53: "Moderate Drizzle",
    61: "Light Rain",
    63: "Moderate Rain",
    65: "Heavy Rain",
    80: "Rain Showers",
    81: "Heavy Showers",
    95: "Thunderstorm",
}


def _derive_farming_advice(cur_temp: float, rain_mm: float, wind_kmh: float, max_rain_prob: float) -> str:
    if rain_mm > 5 or max_rain_prob >= 65:
        return "High rain probability ahead: harvest ripe tomatoes/vegetables early, clear field drainage, and avoid foliar spraying."
    if cur_temp >= 36:
        return "Heat stress watch: irrigate during early morning/evening, apply mulch around root zones, and harvest greens before 9 AM."
    if wind_kmh >= 25:
        return "Gusty winds detected: stake tall banana/tomato plants and pause drone or knapsack spraying."
    return "Favorable field conditions: ideal window for transplanting, organic neem spraying, and scheduled harvesting."


async def fetch_live_weather(district: str = "Coimbatore", lat: float | None = None, lng: float | None = None) -> dict[str, Any]:
    """Fetch real live current + 7-day weather from Open-Meteo API with SQLite caching."""
    d_lat, d_lng = DISTRICT_COORDS.get(district, (10.6609, 77.0048))
    q_lat = lat if lat is not None else d_lat
    q_lng = lng if lng is not None else d_lng

    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={q_lat}&longitude={q_lng}"
        "&current=temperature_2m,relative_humidity_2m,rain,weather_code,wind_speed_10m"
        "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max"
        "&timezone=Asia%2FKolkata"
    )
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")

    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            raw = resp.json()

        cur = raw.get("current", {})
        daily = raw.get("daily", {})
        dates = daily.get("time", [])
        forecast_7d = []
        max_prob = 0.0
        for idx, dt in enumerate(dates[:7]):
            prob = float((daily.get("precipitation_probability_max") or [0])[idx] or 0)
            max_prob = max(max_prob, prob)
            wcode = int((daily.get("weather_code") or [0])[idx] or 0)
            forecast_7d.append({
                "date": dt,
                "temp_max": float((daily.get("temperature_2m_max") or [0])[idx] or 0),
                "temp_min": float((daily.get("temperature_2m_min") or [0])[idx] or 0),
                "rain_mm": float((daily.get("precipitation_sum") or [0])[idx] or 0),
                "rain_prob": prob,
                "condition": WMO_LABELS.get(wcode, "Fair"),
            })

        cur_temp = float(cur.get("temperature_2m", 0))
        cur_rain = float(cur.get("rain", 0))
        cur_wind = float(cur.get("wind_speed_10m", 0))
        cur_code = int(cur.get("weather_code", 0))

        payload = {
            "source": "Open-Meteo Live API",
            "live": True,
            "district": district,
            "lat": q_lat,
            "lng": q_lng,
            "fetched_at": now_iso,
            "current": {
                "temperature_c": cur_temp,
                "humidity_pct": float(cur.get("relative_humidity_2m", 0)),
                "wind_kmh": cur_wind,
                "rain_mm": cur_rain,
                "weather_code": cur_code,
                "condition": WMO_LABELS.get(cur_code, "Fair"),
            },
            "forecast_7d": forecast_7d,
            "farming_advice": _derive_farming_advice(cur_temp, cur_rain, cur_wind, max_prob),
        }

        conn = get_connection()
        conn.execute(
            """
            INSERT INTO weather_cache (district, lat, lng, payload_json, fetched_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(district) DO UPDATE SET payload_json = excluded.payload_json, fetched_at = excluded.fetched_at
            """,
            (district, q_lat, q_lng, json.dumps(payload), now_iso),
        )
        conn.commit()
        conn.close()
        return payload
    except Exception as exc:
        logger.warning("Open-Meteo live fetch failed (%s); checking cached real response.", exc)
        conn = get_connection()
        cached = conn.execute("SELECT payload_json, fetched_at FROM weather_cache WHERE district = ?", (district,)).fetchone()
        conn.close()
        if cached:
            data = json.loads(cached["payload_json"])
            data["live"] = False
            data["cached_at"] = cached["fetched_at"]
            return data
        return {
            "source": "Open-Meteo Live API",
            "live": False,
            "error": "Live weather network unreachable from current environment; connect internet to refresh Open-Meteo telemetry.",
            "district": district,
            "lat": q_lat,
            "lng": q_lng,
            "current": None,
            "forecast_7d": [],
            "farming_advice": "Ensure internet access for live Open-Meteo weather updates.",
        }


async def fetch_agmarknet_live(crop: str) -> dict[str, Any] | None:
    """Query data.gov.in AGMARKNET API if DATA_GOV_API_KEY is configured."""
    if not settings.agmarknet_configured:
        return None
    resource_id = "9ef84268-d588-465a-a308-a864a43d0070"
    url = (
        f"https://api.data.gov.in/resource/{resource_id}"
        f"?api-key={settings.DATA_GOV_API_KEY}&format=json&limit=20&filters[commodity]={crop}"
    )
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.json()
    except Exception as exc:
        logger.warning("AGMARKNET live fetch failed: %s", exc)
        return None


class ChatConnectionManager:
    """Manages active WebSocket connections for real-time Farmer <-> Buyer messaging."""

    def __init__(self) -> None:
        self.active: dict[int, list[WebSocket]] = {}

    async def connect(self, user_id: int, ws: WebSocket) -> None:
        await ws.accept()
        self.active.setdefault(user_id, []).append(ws)

    def disconnect(self, user_id: int, ws: WebSocket) -> None:
        conns = self.active.get(user_id, [])
        if ws in conns:
            conns.remove(ws)

    async def send_to_user(self, user_id: int, event: dict[str, Any]) -> None:
        for ws in list(self.active.get(user_id, [])):
            try:
                await ws.send_json(event)
            except Exception:
                self.disconnect(user_id, ws)


chat_manager = ChatConnectionManager()
