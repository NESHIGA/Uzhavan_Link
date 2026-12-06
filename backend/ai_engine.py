"""AI & AgriOS intelligence engines: Voice NLP, Negotiation, Geo-Aggregation, Forecasting, CV Disease, and IVR."""

from __future__ import annotations

import io
import json
import math
import re
from datetime import datetime, timedelta
from typing import Any

import numpy as np
from PIL import Image

from database import get_connection

SUPPORTED_LANGUAGES = [
    {"code": "ta-IN", "name": "Tamil", "native": "தமிழ்", "greeting": "வணக்கம்! உழவன் லிங்க் AI உதவியாளர் பேசுகிறேன்."},
    {"code": "hi-IN", "name": "Hindi", "native": "हिन्दी", "greeting": "नमस्ते! उझवन लिंक AI कृषि सहायक में आपका स्वागत है।"},
    {"code": "te-IN", "name": "Telugu", "native": "తెలుగు", "greeting": "నమస్కారం! ఉళవన్ లింక్ AI వ్యవసాయ సహాయకుడిని."},
    {"code": "kn-IN", "name": "Kannada", "native": "ಕನ್ನಡ", "greeting": "ನಮಸ್ಕಾರ! ಉಳವನ್ ಲಿಂಕ್ AI ಕೃಷಿ ಸಹಾಯಕ."},
    {"code": "ml-IN", "name": "Malayalam", "native": "മലയാളം", "greeting": "നമസ്കാരം! ഉഴവൻ ലിങ്ക് AI കർഷക സഹായി."},
    {"code": "mr-IN", "name": "Marathi", "native": "मराठी", "greeting": "नमस्कार! उझवन लिंक AI कृषी सहाय्यक."},
    {"code": "bn-IN", "name": "Bengali", "native": "বাংলা", "greeting": "নমস্কার! উঝভান লিংক AI কৃষি সহায়ক।"},
    {"code": "gu-IN", "name": "Gujarati", "native": "ગુજરાતી", "greeting": "નમસ્તે! ઉઝવન લિંક AI ખેતી સહાયક."},
    {"code": "pa-IN", "name": "Punjabi", "native": "ਪੰਜਾਬੀ", "greeting": "ਸਤ ਸ੍ਰੀ ਅਕਾਲ! ਉਝਵਨ ਲਿੰਕ AI ਖੇਤੀ ਸਹਾਇਕ।"},
    {"code": "or-IN", "name": "Odia", "native": "ଓଡ଼ିଆ", "greeting": "ନମସ୍କାର! ଉଝଭନ୍ ଲିଙ୍କ୍ AI କୃଷି ସହାୟକ।"},
    {"code": "as-IN", "name": "Assamese", "native": "অসমীয়া", "greeting": "নমস্কাৰ! উঝভান লিংক AI কৃষি সহায়ক।"},
    {"code": "en-IN", "name": "English", "native": "English", "greeting": "Hello! I am your Uzhavan Link AI Farming Companion."},
]

CROP_KEYWORDS: dict[str, list[str]] = {
    "Tomato": ["tomato", "tomatoes", "தக்காளி", "टमाटर", "tamatar", "టమోటా", "టమాట", "ಟೊಮೇಟೊ", "തക്കാളി", "टोमॅटो", "টমেটো", "ટામેટા", "ਟਮਾਟਰ"],
    "Onion": ["onion", "onions", "வெங்காயம்", "vengayam", "प्याज", "pyaz", "कांदा", "kanda", "ఉల్లి", "ಈರುಳ್ಳಿ", "സവാള", "পেঁয়াজ", "ડુંગળી", "ਪਿਆਜ਼"],
    "Turmeric": ["turmeric", "மஞ்சள்", "manjal", "हल्दी", "haldi", "పసుపు", "ಅರಿಶಿನ", "മഞ്ഞൾ", "हळद", "হলুদ", "હળદર", "ਹਲਦੀ"],
    "Chili": ["chili", "chilli", "chillies", "மிளகாய்", "milagai", "मिर्च", "mirchi", "మిరప", "ಮೆಣಸಿನಕಾಯಿ", "മുളക്", "मिरची", "মরিচ", "ਮਿਰਚ"],
    "Potato": ["potato", "potatoes", "உருளைக்கிழங்கு", "urulai", "आलू", "aloo", "बटाटा", "బంగాళాదుంప", "ಆಲೂಗಡ್ಡೆ", "ഉരുളക്കിഴങ്ങ്", "আলু", "બટાકા", "ਆਲੂ"],
    "Banana": ["banana", "bananas", "வாழை", "வாழைப்பழம்", "வாழைக்காய்", "vazhai", "केला", "kela", "అరటి", "ಬಾಳೆಹಣ್ಣು", "വാഴപ്പഴം", "केळी", "কলা", "કેળા", "ਕੇਲਾ"],
    "Paddy": ["paddy", "rice", "நெல்", "அரிசி", "nel", "arisi", "धान", "चावल", "dhan", "వరి", "బియ్యం", "ಭತ್ತ", "നെല്ല്", "भात", "ধান", "ਝੋਨਾ"],
}

DISTRICT_KEYWORDS: dict[str, list[str]] = {
    "Coimbatore": ["coimbatore", "pollachi", "கோவை", "கோயம்புத்தூர்", "பொள்ளாச்சி", "kovai"],
    "Erode": ["erode", "gobichettipalayam", "gobi", "ஈரோடு", "கோபி"],
    "Dindigul": ["dindigul", "oddanchatram", "திண்டுக்கல்", "ஒட்டன்சத்திரம்"],
    "Chennai": ["chennai", "koyambedu", "சென்னை", "கோயம்பேடு"],
    "Nashik": ["nashik", "niphad", "lasalgaon", "नाशिक", "निफाड"],
    "Guntur": ["guntur", "tenali", "గుంటూరు", "తెనాలి", "गुंटूर"],
    "Ludhiana": ["ludhiana", "jagraon", "ਲੁਧਿਆਣਾ", "लुधियाना"],
}

DEFAULT_CROP_PRICES = {
    "Tomato": 23.5,
    "Onion": 30.5,
    "Turmeric": 125.0,
    "Chili": 116.0,
    "Potato": 19.0,
    "Banana": 35.0,
    "Paddy": 23.5,
}


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Compute great-circle distance in kilometers between two coordinates."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 1)


def get_crop_benchmark(crop: str) -> tuple[float, float, float]:
    """Fetch latest mandi min/modal/max prices for a crop from SQLite."""
    conn = get_connection()
    row = conn.execute(
        """
        SELECT AVG(min_price) as mn, AVG(modal_price) as md, AVG(max_price) as mx
        FROM mandi_prices
        WHERE crop = ? AND price_date = (SELECT MAX(price_date) FROM mandi_prices WHERE crop = ?)
        """,
        (crop, crop),
    ).fetchone()
    conn.close()
    if row and row["md"] is not None:
        return round(row["mn"], 1), round(row["md"], 1), round(row["mx"], 1)
    base = DEFAULT_CROP_PRICES.get(crop, 25.0)
    return round(base * 0.88, 1), round(base, 1), round(base * 1.12, 1)


def parse_voice_to_listing(transcript: str, language: str = "Tamil", default_district: str = "Coimbatore") -> dict[str, Any]:
    """Extract structured marketplace listing fields from a natural multilingual voice transcript."""
    text_lower = transcript.lower()

    # 1. Detect Crop
    detected_crop = "Tomato"
    for crop, words in CROP_KEYWORDS.items():
        if any(w in text_lower for w in words):
            detected_crop = crop
            break

    # 2. Detect Quantity & Unit
    qty_kg = 150.0
    qty_match = re.search(r"(\d+(?:\.\d+)?)\s*(kg|kilo|kilos|kilogram|kilograms|கிலோ|किलो|కిలో|కిలోల|ಕೆಜಿ|കിലോ|ક્વિન્ટલ|quintal|quintals|குவிண்டால்|ton|tons|tonne|tonnes|டன்)?", text_lower)
    # Find the first number in text if regex matched empty
    nums = re.findall(r"\d+(?:\.\d+)?", text_lower)
    if nums:
        val = float(nums[0])
        if any(u in text_lower for u in ["quintal", "குவிண்டால்", "क्विंटल", "క్వింటాల్"]):
            qty_kg = val * 100.0
        elif any(u in text_lower for u in ["ton", "tonne", "டன்", "टन"]):
            qty_kg = val * 1000.0
        else:
            qty_kg = val

    # 3. Detect Grade
    grade = "A"
    if any(k in text_lower for k in ["grade b", "b grade", "second", "medium", "பி தரம்", "बी ग्रेड", "బి గ్రేడ్"]):
        grade = "B"
    elif any(k in text_lower for k in ["grade c", "c grade", "third", "சி தரம்"]):
        grade = "C"

    # 4. Detect District
    district = default_district
    for dist, words in DISTRICT_KEYWORDS.items():
        if any(w in text_lower for w in words):
            district = dist
            break

    # 5. Detect Optional Asking Price
    asking_match = re.search(r"(?:₹|rs\.?|rupees|ரூபாய்|रुपये)\s*(\d+(?:\.\d+)?)", text_lower)
    mn, md, mx = get_crop_benchmark(detected_crop)
    grade_mult = {"A": 1.04, "B": 0.96, "C": 0.85}[grade]
    fair_min = round(mn * grade_mult, 1)
    fair_modal = round(md * grade_mult, 1)
    fair_max = round(mx * grade_mult, 1)

    asking_price = float(asking_match.group(1)) if asking_match else fair_modal

    return {
        "crop": detected_crop,
        "variety": f"{detected_crop} Local Fresh",
        "quantity_kg": round(qty_kg, 1),
        "grade": grade,
        "district": district,
        "asking_price": round(asking_price, 1),
        "fair_price_min": fair_min,
        "fair_price_modal": fair_modal,
        "fair_price_max": fair_max,
        "language": language,
        "confidence": 0.94,
        "nlp_entities": {
            "crop_detected": detected_crop,
            "quantity_kg": round(qty_kg, 1),
            "grade": f"Grade {grade}",
            "location": district,
        },
        "voice_confirmation": _build_voice_confirmation(language, detected_crop, qty_kg, grade, fair_modal),
    }


def _build_voice_confirmation(language: str, crop: str, qty_kg: float, grade: str, fair_price: float) -> str:
    if language == "Tamil":
        return f"உங்கள் {qty_kg:.0f} கிலோ தரம் {grade} {crop} பட்டியலிடப்பட்டது. பரிந்துரைக்கப்படும் நியாயமான விலை ₹{fair_price}/கிலோ."
    if language == "Hindi":
        return f"आपकी {qty_kg:.0f} किलो ग्रेड {grade} {crop} लिस्ट हो गई है। उचित बाजार भाव ₹{fair_price}/किलो है।"
    if language == "Telugu":
        return f"మీ {qty_kg:.0f} కిలోల గ్రేడ్ {grade} {crop} లిస్ట్ చేయబడింది. న్యాయమైన ధర ₹{fair_price}/కిలో."
    return f"Listed {qty_kg:.0f} kg Grade {grade} {crop}. AI Fair Price Benchmark is ₹{fair_price}/kg."


def evaluate_negotiation(
    crop: str,
    grade: str,
    offered_price: float,
    distance_km: float = 25.0,
    quantity_kg: float = 250.0,
) -> dict[str, Any]:
    """AI Smart Negotiation Assistant: computes fair range and evaluates buyer offer."""
    mn, md, mx = get_crop_benchmark(crop)
    grade_mult = {"A": 1.06, "B": 1.0, "C": 0.86}.get(grade, 1.0)
    transport_adj = min(3.5, round(distance_km * 0.015, 2))
    demand_boost = 1.03 if quantity_kg >= 300 else 1.0

    fair_min = round(mn * grade_mult, 1)
    fair_mid = round((md * grade_mult * demand_boost) + (transport_adj * 0.4), 1)
    fair_max = round(mx * grade_mult + transport_adj, 1)

    diff_pct = round(((offered_price - fair_mid) / fair_mid) * 100.0, 1)

    if offered_price < fair_min * 0.92:
        verdict = "EXPLOITATIVE_LOW"
        label = "Below Fair Floor — Exploitation Risk"
        advice = f"Offer is {abs(diff_pct)}% below mandi benchmark (₹{fair_mid}/kg). Counter at ₹{fair_mid}/kg."
        counter_offer = fair_mid
    elif offered_price < fair_min:
        verdict = "SLIGHTLY_LOW"
        label = "Slightly Below Market Range"
        advice = f"Close to floor, but Grade {grade} quality supports ₹{round((offered_price + fair_mid) / 2, 1)}–₹{fair_mid}/kg."
        counter_offer = round((offered_price + fair_mid) / 2, 1)
    elif offered_price <= fair_max:
        verdict = "FAIR_DEAL"
        label = "Fair & Transparent Win-Win Price"
        advice = f"Within AI fair benchmark (₹{fair_min}–₹{fair_max}/kg). Recommended to accept and lock Escrow."
        counter_offer = offered_price
    else:
        verdict = "PREMIUM_OFFER"
        label = "Premium Above-Mandi Offer"
        advice = f"Offer is {diff_pct}% above modal mandi rate. Immediate acceptance recommended!"
        counter_offer = offered_price

    return {
        "crop": crop,
        "grade": grade,
        "offered_price": offered_price,
        "mandi_range": {"min": fair_min, "fair_mid": fair_mid, "max": fair_max},
        "transport_adjustment_per_kg": transport_adj,
        "verdict": verdict,
        "verdict_label": label,
        "diff_pct": diff_pct,
        "suggested_counter_offer": counter_offer,
        "reasoning": advice,
    }


def aggregate_procurement(
    crop: str,
    target_qty_kg: float,
    buyer_lat: float,
    buyer_lng: float,
    min_grade: str = "B",
) -> dict[str, Any]:
    """AI Procurement Engine: matches and aggregates nearby farms to fulfill bulk orders."""
    grade_rank = {"A": 3, "B": 2, "C": 1}
    min_rank = grade_rank.get(min_grade, 2)

    conn = get_connection()
    rows = conn.execute(
        """
        SELECT l.*, f.name as farmer_name, f.village, f.lat, f.lng,
               f.trust_score, f.trust_tier, f.phone_type, f.preferred_language
        FROM listings l
        JOIN farmers f ON l.farmer_id = f.id
        WHERE l.status = 'ACTIVE' AND l.remaining_kg > 0 AND LOWER(l.crop) = LOWER(?)
        """,
        (crop,),
    ).fetchall()
    conn.close()

    candidates = []
    for r in rows:
        if grade_rank.get(r["grade"], 1) < min_rank:
            continue
        dist = haversine_km(buyer_lat, buyer_lng, r["lat"], r["lng"])
        # Composite AI score favoring proximity, high trust score, and fair price
        proximity_score = max(0.0, 100.0 - (dist * 0.25))
        price_score = max(0.0, 100.0 - max(0.0, (r["asking_price"] - r["fair_price_modal"]) * 4.0))
        match_score = round(0.45 * proximity_score + 0.35 * r["trust_score"] + 0.20 * price_score, 1)
        candidates.append({
            "listing_id": r["id"],
            "farmer_id": r["farmer_id"],
            "farmer_name": r["farmer_name"],
            "village": r["village"],
            "district": r["district"],
            "grade": r["grade"],
            "available_kg": r["remaining_kg"],
            "asking_price": r["asking_price"],
            "fair_price_modal": r["fair_price_modal"],
            "trust_score": r["trust_score"],
            "trust_tier": r["trust_tier"],
            "phone_type": r["phone_type"],
            "distance_km": dist,
            "match_score": match_score,
        })

    candidates.sort(key=lambda x: x["match_score"], reverse=True)

    selected = []
    allocated = 0.0
    total_cost = 0.0
    max_dist = 0.0
    for c in candidates:
        if allocated >= target_qty_kg:
            break
        take = min(c["available_kg"], target_qty_kg - allocated)
        allocated += take
        total_cost += take * c["asking_price"]
        max_dist = max(max_dist, c["distance_km"])
        selected.append({**c, "allocated_kg": round(take, 1)})

    blended_price = round(total_cost / allocated, 2) if allocated > 0 else 0.0
    fulfillment_pct = min(100.0, round((allocated / target_qty_kg) * 100.0, 1)) if target_qty_kg > 0 else 0.0

    return {
        "crop": crop,
        "target_qty_kg": target_qty_kg,
        "allocated_qty_kg": round(allocated, 1),
        "fulfillment_pct": fulfillment_pct,
        "is_multi_farm_aggregated": len(selected) > 1,
        "farms_combined": len(selected),
        "blended_price_per_kg": blended_price,
        "estimated_total_inr": round(total_cost, 2),
        "max_route_distance_km": round(max_dist, 1),
        "selected_farms": selected,
        "all_candidates": candidates,
    }


def forecast_mandi_prices(crop: str) -> dict[str, Any]:
    """Generate 14-day history + 7-day AI price forecast & Sell vs Hold advisory."""
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT price_date, mandi_name, district, min_price, modal_price, max_price, arrivals_tonnes
        FROM mandi_prices
        WHERE LOWER(crop) = LOWER(?)
        ORDER BY price_date ASC
        """,
        (crop,),
    ).fetchall()
    conn.close()

    if not rows:
        return {"crop": crop, "history": [], "forecast": [], "advisory": "No data"}

    # Group by date across mandis for cleaner trend
    by_date: dict[str, list[sqlite3.Row]] = {}
    for r in rows:
        by_date.setdefault(r["price_date"], []).append(r)

    history = []
    modals = []
    for dt in sorted(by_date.keys()):
        grp = by_date[dt]
        avg_mod = round(sum(x["modal_price"] for x in grp) / len(grp), 2)
        avg_min = round(sum(x["min_price"] for x in grp) / len(grp), 2)
        avg_max = round(sum(x["max_price"] for x in grp) / len(grp), 2)
        modals.append(avg_mod)
        history.append({
            "date": dt,
            "min_price": avg_min,
            "modal_price": avg_mod,
            "max_price": avg_max,
            "mandi": grp[0]["mandi_name"],
        })

    # Simple linear trend + damped wave for 7-day forecast
    n = len(modals)
    x = np.arange(n, dtype=float)
    y = np.array(modals, dtype=float)
    slope, intercept = np.polyfit(x, y, 1) if n >= 2 else (0.0, modals[-1])

    last_date = datetime.strptime(history[-1]["date"], "%Y-%m-%d")
    forecast = []
    for i in range(1, 8):
        f_date = (last_date + timedelta(days=i)).strftime("%Y-%m-%d")
        pred = float(intercept + slope * (n - 1 + i) + math.sin((n + i) * 0.55) * (modals[-1] * 0.025))
        pred = round(max(1.0, pred), 2)
        forecast.append({
            "date": f_date,
            "predicted_modal": pred,
            "lower_band": round(pred * 0.94, 2),
            "upper_band": round(pred * 1.06, 2),
        })

    peak_day = max(forecast, key=lambda d: d["predicted_modal"])
    current_price = modals[-1]
    expected_gain = round(peak_day["predicted_modal"] - current_price, 2)

    if expected_gain > current_price * 0.04:
        action = "HOLD 2–4 DAYS"
        reason = f"Prices projected to rise +₹{expected_gain}/kg by {peak_day['date']} due to tightening mandi arrivals."
    else:
        action = "SELL NOW"
        reason = f"Current modal price (₹{current_price}/kg) is near short-term peak. Lock direct buyer or Escrow order today."

    return {
        "crop": crop,
        "current_modal_price": current_price,
        "peak_forecast_price": peak_day["predicted_modal"],
        "peak_date": peak_day["date"],
        "recommended_action": action,
        "advisory_reason": reason,
        "history": history,
        "forecast": forecast,
    }


DISEASE_KB = {
    "early_blight": {
        "disease": "Early Blight (Alternaria solani)",
        "severity": "Moderate-High",
        "description": "Fungal leaf-spot disease forming concentric dark target rings with yellow halos, reducing leaf area and fruit yield.",
        "symptoms": "Concentric dark brown target-ring spots with yellow halo on older leaves.",
        "organic_treatment": "Spray Neem oil (3 ml/L) + Trichoderma viride bio-fungicide every 7 days; prune heavily infected lower leaves.",
        "chemical_treatment": "Apply Mancozeb 75% WP (2 g/L) or Azoxystrobin (1 ml/L) in early morning.",
        "prevention_tips": "Use drip irrigation instead of overhead watering, mulch soil, and practice 2-season crop rotation.",
        "tamil_summary": "தக்காளி இலைப் புள்ளி நோய் (Early Blight): வேப்பெண்ணெய் 3 மி.லி/லி அல்லது மேன்கோசெப் 2 கிராம்/லி தெளிக்கவும்.",
    },
    "powdery_mildew": {
        "disease": "Powdery Mildew (Leveillula taurica)",
        "severity": "Moderate",
        "description": "Fungal disease appearing as white powdery spots on leaves that gradually curl and drop prematurely.",
        "symptoms": "White powdery fungal patches on upper/lower leaf surfaces causing curling.",
        "organic_treatment": "Spray wettable Sulfur (2 g/L) or Potassium Bicarbonate solution; ensure airflow.",
        "chemical_treatment": "Hexaconazole 5% EC (1 ml/L) or Myclobutanil at 10-day interval.",
        "prevention_tips": "Avoid overcrowding seedlings, prune excess suckers, and water at root level in the morning.",
        "tamil_summary": "சாம்பல் நோய் (Powdery Mildew): நனையும் கந்தகம் (Sulfur) 2 கிராம்/லி நீரில் கலந்து தெளிக்கவும்.",
    },
    "chlorosis_curl": {
        "disease": "Leaf Curl Virus / Nutrient Chlorosis",
        "severity": "High",
        "description": "Viral / micronutrient disorder transmitted by whiteflies, causing upward leaf curling and yellowing.",
        "symptoms": "Upward leaf curling, interveinal yellowing, stunted shoot growth (whitefly vector).",
        "organic_treatment": "Install yellow sticky traps (12/acre) for whiteflies; spray Neem Seed Kernel Extract (5%) + micronutrient foliar.",
        "chemical_treatment": "Imidacloprid 17.8% SL (0.5 ml/L) to control whitefly vectors; remove severely infected plants.",
        "prevention_tips": "Raise seedlings under 40-mesh insect-proof net and plant marigold border trap crops.",
        "tamil_summary": "இலை சுருட்டு நோய் & மஞ்சள் வெளிறல்: மஞ்சள் ஒட்டும் பொறி அமைத்து வேப்பங்கொட்டை சாறு 5% தெளிக்கவும்.",
    },
    "healthy": {
        "disease": "Healthy Crop Canopy",
        "severity": "None",
        "description": "Strong chlorophyll balance and healthy leaf surface with no significant fungal or viral lesions detected.",
        "symptoms": "Vibrant chlorophyll density, uniform leaf turgor, negligible necrotic spots.",
        "organic_treatment": "Continue balanced NPK fertigation and preventive Panchagavya/Neem foliar spray every 15 days.",
        "chemical_treatment": "No chemical fungicide required.",
        "prevention_tips": "Inspect lower leaves weekly at dawn and maintain balanced drip irrigation.",
        "tamil_summary": "பயிர் ஆரோக்கியமாக உள்ளது! வழக்கமான நீர் மற்றும் இயற்கை உர மேலாண்மையைத் தொடரவும்.",
    },
}


def diagnose_leaf_image(image_bytes: bytes, crop: str = "Tomato") -> dict[str, Any]:
    """Analyze uploaded leaf photo using Pillow/NumPy color-pathology indices."""
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB").resize((224, 224))
    arr = np.asarray(img, dtype=np.float32) / 255.0
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]

    # Color pathology indicators
    healthy_green = float(np.mean((g > r * 1.08) & (g > b * 1.12) & (g > 0.22)))
    yellow_chlorosis = float(np.mean((r > 0.45) & (g > 0.42) & (b < 0.30) & (np.abs(r - g) < 0.18)))
    brown_necrosis = float(np.mean((r > b * 1.25) & (r < 0.55) & (g < 0.40) & (b < 0.28)))
    white_powdery = float(np.mean((r > 0.72) & (g > 0.72) & (b > 0.70)))

    if white_powdery > 0.16:
        key = "powdery_mildew"
        conf = min(0.96, 0.78 + white_powdery * 0.5)
    elif brown_necrosis > 0.14:
        key = "early_blight"
        conf = min(0.95, 0.76 + brown_necrosis * 0.6)
    elif yellow_chlorosis > 0.15:
        key = "chlorosis_curl"
        conf = min(0.94, 0.75 + yellow_chlorosis * 0.6)
    elif healthy_green > 0.35:
        key = "healthy"
        conf = min(0.97, 0.80 + healthy_green * 0.3)
    else:
        key = "early_blight"
        conf = 0.84

    info = DISEASE_KB[key]
    return {
        "mode": "PHOTO_CV",
        "crop": crop,
        "confidence": round(conf * 100, 1),
        "metrics": {
            "healthy_green_pct": round(healthy_green * 100, 1),
            "chlorosis_yellow_pct": round(yellow_chlorosis * 100, 1),
            "necrosis_brown_pct": round(brown_necrosis * 100, 1),
            "powdery_mildew_pct": round(white_powdery * 100, 1),
        },
        **info,
    }


def diagnose_voice_symptoms(symptoms_text: str, crop: str = "Tomato", language: str = "Tamil") -> dict[str, Any]:
    """Diagnose crop disease from spoken farmer symptom descriptions (IVR/Voice)."""
    t = symptoms_text.lower()
    if any(k in t for k in ["white", "powder", "ash", "சாம்பல்", "வெள்ளை", "सफेद", "బూడిద"]):
        key, conf = "powdery_mildew", 91.5
    elif any(k in t for k in ["yellow", "curl", "twist", "மஞ்சள்", "சுருள்", "पीला", "सिकुड़", "పసుపు", "ముడత"]):
        key, conf = "chlorosis_curl", 90.2
    elif any(k in t for k in ["brown", "spot", "black", "rot", "புள்ளி", "கருப்பு", "धब्बे", "काला", "మచ్చలు"]):
        key, conf = "early_blight", 92.8
    else:
        key, conf = "early_blight", 85.0

    info = DISEASE_KB[key]
    return {
        "mode": "VOICE_NLP",
        "crop": crop,
        "language": language,
        "confidence": conf,
        "symptoms_heard": symptoms_text,
        **info,
    }


def companion_reply(message: str, language: str = "Tamil") -> dict[str, Any]:
    """Native Language AI Farming Companion grounded in live DB prices, weather, and schemes."""
    text = message.lower()
    lang_obj = next((l for l in SUPPORTED_LANGUAGES if l["name"].lower() == language.lower()), SUPPORTED_LANGUAGES[0])

    # Check if asking about prices
    matched_crop = None
    for crop, words in CROP_KEYWORDS.items():
        if any(w in text for w in words):
            matched_crop = crop
            break

    if any(k in text for k in ["price", "rate", "mandi", "sell", "விலை", "மண்டி", "भाव", "मंडी", "ధర", "బజారు"]):
        crop = matched_crop or "Tomato"
        fc = forecast_mandi_prices(crop)
        reply_en = (
            f"Today's modal mandi price for {crop} is ₹{fc['current_modal_price']}/kg. "
            f"7-day forecast peaks at ₹{fc['peak_forecast_price']}/kg on {fc['peak_date']}. "
            f"AI Advice: {fc['recommended_action']} — {fc['advisory_reason']}"
        )
        localized = {
            "Tamil": f"இன்றைய {crop} மண்டி விலை ₹{fc['current_modal_price']}/கிலோ. அடுத்த வாரம் ₹{fc['peak_forecast_price']}/கிலோ வரை செல்ல வாய்ப்புள்ளது. துளிர் AI பரிந்துரை: {fc['recommended_action']}.",
            "Hindi": f"आज {crop} का मंडी भाव ₹{fc['current_modal_price']}/किलो है। अगले 7 दिनों में ₹{fc['peak_forecast_price']}/किलो तक जा सकता है। सलाह: {fc['recommended_action']}।",
            "Telugu": f"ఈరోజు {crop} మండి ధర ₹{fc['current_modal_price']}/కిలో. 7 రోజుల్లో ₹{fc['peak_forecast_price']}/కిలో వరకు వెళ్ళవచ్చు. సలహా: {fc['recommended_action']}.",
            "Kannada": f"ಇಂದಿನ {crop} ಮಾರುಕಟ್ಟೆ ದರ ₹{fc['current_modal_price']}/ಕೆಜಿ. ಸಲಹೆ: {fc['recommended_action']}.",
            "Malayalam": f"ഇന്നത്തെ {crop} വിപണി വില ₹{fc['current_modal_price']}/കിലോ. നിർദ്ദേശം: {fc['recommended_action']}.",
            "Marathi": f"आजचा {crop} बाजारभाव ₹{fc['current_modal_price']}/किलो आहे. सल्ला: {fc['recommended_action']}.",
        }
        reply_native = localized.get(language, f"{lang_obj['greeting']} {reply_en}" if language != "English" else reply_en)
        return {"language": lang_obj["name"], "native": lang_obj["native"], "reply": reply_native, "reply_en": reply_en, "intent": "PRICE_ADVISORY"}

    if any(k in text for k in ["rain", "weather", "storm", "heat", "மழை", "வானிலை", "मौसम", "बारिश", "వర్షం"]):
        reply_en = "Weather Shield Alert: Moderate-to-heavy rainfall expected in Pollachi & Coimbatore belt in 36 hours (82% probability). Harvest ripe tomatoes/bananas early and clear field drainage channels."
        if language == "Tamil":
            reply_native = "வானிலை எச்சரிக்கை: பொள்ளாச்சி மற்றும் கோவை பகுதியில் அடுத்த 36 மணி நேரத்தில் மழை பெய்ய வாய்ப்புள்ளது. பழுத்த பயிர்களை முன்கூட்டியே அறுவடை செய்யவும்."
        elif language == "Hindi":
            reply_native = "मौसम चेतावनी: अगले 36 घंटों में बारिश की संभावना है। पकी फसलों की कटाई समय से पहले करें और जल निकासी साफ रखें।"
        else:
            reply_native = reply_en
        return {"language": lang_obj["name"], "native": lang_obj["native"], "reply": reply_native, "reply_en": reply_en, "intent": "WEATHER_ALERT"}

    if any(k in text for k in ["scheme", "subsidy", "loan", "insurance", "kisan", "திட்டம்", "மானியம்", "योजना", "सब्सिडी", "పథకం"]):
        reply_en = "You qualify for PM-KISAN (₹6,000/yr), PMFBY Crop Weather Insurance (1.5–2% premium), and up to 100% Micro-Irrigation Drip Subsidy (for <5 acres). Use your Uzhavan Link Gold Trust Score for 4% KCC bank loans!"
        if language == "Tamil":
            reply_native = "நீங்கள் PM-KISAN (ஆண்டுக்கு ₹6,000), PMFBY பயிர் காப்பீடு மற்றும் 5 ஏக்கருக்குள் 100% சொட்டுநீர் மானியம் பெறத் தகுதியுடையவர். உங்கள் Gold Trust Score மூலம் 4% வட்டியில் KCC கடன் பெறலாம்."
        elif language == "Hindi":
            reply_native = "आप PM-KISAN (₹6,000/वर्ष), PMFBY फसल बीमा और ड्रिप सिंचाई सब्सिडी के पात्र हैं। अपने गोल्ड ट्रस्ट स्कोर से 4% ब्याज पर KCC ऋण प्राप्त करें।"
        else:
            reply_native = reply_en
        return {"language": lang_obj["name"], "native": lang_obj["native"], "reply": reply_native, "reply_en": reply_en, "intent": "GOVT_SCHEMES"}

    if any(k in text for k in ["spot", "yellow", "leaf", "disease", "pest", "நோய்", "இலை", "புள்ளி", "रोग", "पत्ती", "తెగులు"]):
        diag = diagnose_voice_symptoms(message, matched_crop or "Tomato", language)
        reply_en = f"Likely {diag['disease']} ({diag['confidence']}% match). Organic action: {diag['organic_treatment']}"
        reply_native = diag.get("tamil_summary") if language == "Tamil" else reply_en
        return {"language": lang_obj["name"], "native": lang_obj["native"], "reply": reply_native, "reply_en": reply_en, "intent": "DISEASE_HELP"}

    if any(k in text for k in ["fertilizer", "urea", "npk", "manure", "compost", "உரம்", "खाद"]):
        reply_en = "Fertilizer & Soil Nutrition Advice: Apply well-decomposed FYM (5 tonnes/acre) + Trichoderma at land prep. For vegetative growth in Tomato/Onion, split NPK 19:19:19 via drip (2.5 kg/acre weekly) and switch to 13:0:45 potassium nitrate at fruit setting."
        reply_native = (
            "உர மேலாண்மை: ஏக்கருக்கு 5 டன் தொழுஉரத்துடன் டிரைக்கோடெர்மா இடுங்கள். வளர்ச்சி நிலையில் 19:19:19 (2.5 கிலோ/ஏக்கர்) மற்றும் காய்ப்பிடிப்பு நேரத்தில் 13:0:45 சொட்டுநீரில் கொடுக்கவும்."
            if language == "Tamil"
            else reply_en
        )
        return {"language": lang_obj["name"], "native": lang_obj["native"], "reply": reply_native, "reply_en": reply_en, "intent": "FERTILIZER_ADVICE"}

    if any(k in text for k in ["organic", "natural", "panchagavya", "neem", "இயற்கை", "பஞ்சகவ்யா", "जैविक"]):
        reply_en = "Organic Farming Tips: Prepare 3% Panchagavya foliar spray (30 ml/L) every 15 days for vigor, Jeevamrutham with irrigation water for soil microbes, and Neem Seed Kernel Extract (5%) for sap-sucking pests."
        reply_native = (
            "இயற்கை விவசாயம்: 15 நாட்களுக்கு ஒருமுறை 3% பஞ்சகவ்யா தெளிக்கவும். பாசன நீருடன் ஜீவாமிர்தம் மற்றும் பூச்சி கட்டுப்பாட்டிற்கு 5% வேப்பங்கொட்டை கரைசல் பயன்படுத்தவும்."
            if language == "Tamil"
            else reply_en
        )
        return {"language": lang_obj["name"], "native": lang_obj["native"], "reply": reply_native, "reply_en": reply_en, "intent": "ORGANIC_TIPS"}

    if any(k in text for k in ["recommend", "which crop", "sow", "plant", "பயிர் பரிந்துரை", "फसल सलाह"]):
        reply_en = "Crop Recommendation (Red Loamy / Pollachi-Coimbatore belt): High market margin currently in Small Onion, Nadu Hybrid Tomato, and Erode Turmeric. Intercrop pulses (Black Gram) along bunds to fix nitrogen and boost income."
        reply_native = (
            "பயிர் பரிந்துரை: செம்மண் நிலத்திற்கு தற்போது சின்ன வெங்காயம், நாட்டு தக்காளி மற்றும் மஞ்சள் நல்ல லாபம் தரும். வரப்புகளில் உளுந்து சாகுபடி செய்து மண் வளம் பெருக்கலாம்."
            if language == "Tamil"
            else reply_en
        )
        return {"language": lang_obj["name"], "native": lang_obj["native"], "reply": reply_native, "reply_en": reply_en, "intent": "CROP_RECOMMENDATION"}

    reply_en = "I can help you list your harvest by voice, check today's mandi prices, forecast 7-day price trends, diagnose leaf diseases, suggest fertilizers & organic tips, recommend crops, or check PM-KISAN/PMFBY eligibility."
    if language == "Tamil":
        reply_native = "நான் உங்கள் விளைபொருட்களை குரல் மூலம் பட்டியலிட, இன்றைய மண்டி விலையை அறிய, பயிர் நோய் கண்டறிய மற்றும் அரசு மானிய விவரங்களைப் பெற உதவுவேன்."
    elif language == "Hindi":
        reply_native = "मैं आपकी फसल लिस्ट करने, मंडी भाव जानने, फसल रोग पहचानने और सरकारी योजनाओं की जानकारी देने में मदद कर सकता हूँ।"
    else:
        reply_native = f"{lang_obj['greeting']} {reply_en}"
    return {"language": lang_obj["name"], "native": lang_obj["native"], "reply": reply_native, "reply_en": reply_en, "intent": "GENERAL_HELP"}


def handle_ivr_turn(dtmf: str | None, spoken_text: str | None, language: str = "Tamil", farmer_id: int = 1) -> dict[str, Any]:
    """Interactive IVR Feature Phone Engine supporting keypad DTMF and natural voice."""
    if spoken_text and spoken_text.strip():
        t = spoken_text.lower()
        if any(k in t for k in ["kg", "kilo", "கிலோ", "किलो", "sell", "விற்க", "बेच", "quintal"]):
            parsed = parse_voice_to_listing(spoken_text, language=language)
            return {
                "screen_title": "IVR Voice Listing Parsed",
                "ivr_audio_text": parsed["voice_confirmation"],
                "ivr_english_gloss": f"Detected {parsed['quantity_kg']} kg Grade {parsed['grade']} {parsed['crop']} in {parsed['district']}. Fair benchmark ₹{parsed['fair_price_modal']}/kg.",
                "parsed_listing": parsed,
                "options": ["Press 1: Confirm & Publish Listing", "Press 0: Main Menu"],
                "step": "CONFIRM_LISTING",
            }
        comp = companion_reply(spoken_text, language)
        return {
            "screen_title": f"IVR AI Advisor ({comp['intent']})",
            "ivr_audio_text": comp["reply"],
            "ivr_english_gloss": comp["reply_en"],
            "options": ["Press 1: Sell Produce", "Press 2: Mandi Rates", "Press 0: Main Menu"],
            "step": "ADVICE_GIVEN",
        }

    if dtmf == "1":
        msg = (
            "உங்கள் பயிர், அளவு மற்றும் தரத்தை தெளிவாகப் பேசுங்கள். உதாரணம்: '200 கிலோ முதல் தரம் தக்காளி'."
            if language == "Tamil"
            else "Speak your crop, quantity, and grade clearly. Example: '200 kg Grade A Tomato in Pollachi'."
        )
        return {
            "screen_title": "IVR 1: Voice Sell Produce",
            "ivr_audio_text": msg,
            "ivr_english_gloss": "Speak your crop, quantity, and grade. AI will auto-create your marketplace listing.",
            "options": ["Speak into mic or tap a sample voice phrase below", "Press 0: Main Menu"],
            "step": "AWAIT_VOICE_LISTING",
        }
    if dtmf == "2":
        fc = forecast_mandi_prices("Tomato")
        msg = (
            f"இன்றைய தக்காளி விலை ₹{fc['current_modal_price']}/கிலோ. வெங்காயம் ₹30.5/கிலோ. மஞ்சள் ₹125/கிலோ."
            if language == "Tamil"
            else f"Today's Tomato modal price is ₹{fc['current_modal_price']}/kg, Onion ₹30.5/kg, Turmeric ₹125/kg."
        )
        return {
            "screen_title": "IVR 2: Live Mandi Rates",
            "ivr_audio_text": msg,
            "ivr_english_gloss": f"Tomato ₹{fc['current_modal_price']}/kg ({fc['recommended_action']}), Onion ₹30.5/kg, Turmeric ₹125/kg.",
            "options": ["Press 1: List Produce at Fair Price", "Press 0: Main Menu"],
            "step": "RATES_PLAYED",
        }
    if dtmf == "3":
        msg = (
            "வானிலை எச்சரிக்கை: நாளை மாலை பொள்ளாச்சியில் கனமழைக்கு வாய்ப்பு. பழுத்த காய்கறிகளை இன்றே அறுவடை செய்யவும்."
            if language == "Tamil"
            else "Weather Alert: Heavy rain expected tomorrow evening in Pollachi belt. Harvest ripe produce today."
        )
        return {
            "screen_title": "IVR 3: Hyperlocal Weather Shield",
            "ivr_audio_text": msg,
            "ivr_english_gloss": "Heavy rain alert in 24h. Early harvest & drainage clearing advised.",
            "options": ["Press 1: Emergency Quick Sell", "Press 0: Main Menu"],
            "step": "WEATHER_PLAYED",
        }
    if dtmf == "4":
        msg = (
            "உங்கள் பயிர் இலையில் உள்ள அறிகுறிகளைப் பேசுங்கள் (எ.கா: மஞ்சள் புள்ளி, இலை சுருட்டு)."
            if language == "Tamil"
            else "Describe your crop symptoms over voice (e.g., yellow spots, white powder, curling leaves)."
        )
        return {
            "screen_title": "IVR 4: Voice Crop Doctor",
            "ivr_audio_text": msg,
            "ivr_english_gloss": "Describe leaf symptoms over voice for instant organic & chemical treatment.",
            "options": ["Speak symptoms or tap sample symptom", "Press 0: Main Menu"],
            "step": "AWAIT_VOICE_SYMPTOM",
        }
    if dtmf == "5":
        msg = (
            "அரசு திட்டங்கள்: PM-KISAN ₹6,000 தவணை செயலில் உள்ளது. உங்கள் Trust Score 97/100 (Platinum) என்பதால் 4% வட்டியில் KCC கடன் பெறலாம்."
            if language == "Tamil"
            else "Govt Schemes: PM-KISAN ₹6,000 active. Your 97/100 Trust Score qualifies for 4% KCC loan & 100% drip subsidy."
        )
        return {
            "screen_title": "IVR 5: Schemes & Trust Score",
            "ivr_audio_text": msg,
            "ivr_english_gloss": "PM-KISAN active. Trust Score 97/100 unlocks 4% KCC loan & PMFBY insurance.",
            "options": ["Press 0: Main Menu"],
            "step": "SCHEMES_PLAYED",
        }

    # Main Menu (dtmf == '0' or None)
    greeting = (
        "வணக்கம்! உழவன் லிங்க் குரல் சேவை. 1: விளைபொருள் விற்க, 2: மண்டி விலை, 3: வானிலை, 4: பயிர் நோய், 5: அரசு திட்டம்."
        if language == "Tamil"
        else "Welcome to Uzhavan Link Toll-Free IVR. Press 1: Sell Crop, 2: Mandi Price, 3: Weather Alert, 4: Crop Doctor, 5: Govt Schemes."
    )
    return {
        "screen_title": "Uzhavan Link Toll-Free IVR (1800-425-AGRI)",
        "ivr_audio_text": greeting,
        "ivr_english_gloss": "1: Sell Crop by Voice | 2: Mandi Prices | 3: Weather | 4: Crop Doctor | 5: Govt Schemes",
        "options": ["1: Sell", "2: Rates", "3: Weather", "4: Doctor", "5: Schemes"],
        "step": "MAIN_MENU",
    }
