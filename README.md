
# 🌱 Uzhavan Link — AI-Powered Agricultural Operating System

> **"Empowering Every Farmer. Connecting Every Market. Growing Every Future."**

## Architecture Highlights

- **Authentication & Security:** JWT Bearer Authentication, password hashing, session persistence and Firebase Phone OTP support.
- **Database:** SQLite and MongoDB configuration support.
- **Live Weather:** Open-Meteo weather integration with farming advice.
- **Farmer & Buyer Modules:** Registration, login, profiles and dashboards.
- **Marketplace:** Product listing, search, filtering and image uploads.
- **Orders & Payments:** Order management, payment integration, invoices and ratings.
- **Real-time Chat:** WebSocket messaging and notifications.
- **AI Assistant:** Agricultural assistance, disease detection and market price forecasting.
- **Additional Features:** Google Maps integration, Dark Mode and English/Tamil language support.

## Quick Start

### 1. Clone the repository

```bash
git clone https://github.com/NESHIGA/Uzhavan_Link.git
cd Uzhavan_Link
```

### 2. Configure environment variables

Copy `.env.example` to `.env` and configure your MongoDB URI and other API keys.

Never upload your actual `.env` file to GitHub.

### 3. Install backend dependencies

```powershell
cd backend
python -m pip install -r requirements.txt
```

### 4. Start backend

```powershell
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

### 5. Open the application

http://127.0.0.1:8000

---

**Uzhavan Link – Empowering Every Farmer. Connecting Every Market. Growing Every Future.**
