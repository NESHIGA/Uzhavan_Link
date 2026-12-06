# 🌱 Uzhavan Link — Production-Ready AI Agricultural Operating System

> **"Empowering Every Farmer. Connecting Every Market. Growing Every Future."**

## Architecture Highlights
- **Pure-White Apple-Style Seed-to-Leaf Intro Animation** (`#FFFFFF` background, cracking green seed, extending root, unfurling twin leaves, floating particles, smooth fade transition).
- **Authentication & Security:** JWT Bearer Auth (`PyJWT` + PBKDF2-SHA256 salted hashing), session persistence, input sanitization, sliding-window rate limiting, plus drop-in **Firebase Phone OTP** (`FIREBASE_*` + `GOOGLE_APPLICATION_CREDENTIALS`).
- **Database Abstraction (`backend/repository.py`):** Runs on **SQLite** out of the box with all production schemas & indexes, and automatically switches to **MongoDB** (`users`, `farmers`, `buyers`, `products`, `orders`, `payments`, `chats`, `notifications`, `market_prices`, `weather`, `diseases`, `ai_chat_history`, `government_schemes`, `proactive_calls`, `wishlist`, `ratings`) as soon as `MONGODB_URI` is set in `.env`.
- **Live Open-Meteo Weather:** Real-time temperature, humidity, wind, rain, 7-day forecast, and automated farming advice (`/api/weather`).
- **Full Modules:** Dashboard, Editable Profile CRUD + Photo Upload, Marketplace CRUD (Search, Filter, Sort, Pagination, Wishlist, Image Upload), Orders + Escrow + Invoices + Payments + Ratings, Realtime WebSocket Chat (Typing, Seen, Unread, Image Sharing), Notifications, Global Search, AI Assistant + Disease CV + 7-Day Price Forecast + 1800 Feature Phone IVR, Google Maps SDK adapter, Dark Mode, and EN/தமிழ் switching.

## Quick Start

1. Copy `.env.example` to `.env` and optionally fill `MONGODB_URI`, `FIREBASE_*`, `GOOGLE_MAPS_API_KEY`, `DATA_GOV_API_KEY`.
2. Double-click `start_uzhavan_link.bat` or run:
   ```powershell
   cd backend
   pip install -r requirements.txt
   python -m uvicorn main:app --host 127.0.0.1 --port 8000
   ```
3. Open `http://127.0.0.1:8000`
   - **Farmer Demo:** `9876543210` / `Farmer@2026`
   - **Buyer Demo:** `9876500001` / `Buyer@2026`
