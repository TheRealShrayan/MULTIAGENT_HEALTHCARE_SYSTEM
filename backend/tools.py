import os
from dotenv import load_dotenv

from langchain_core.tools import tool
from langchain_tavily import TavilySearch
from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings
from backend.emergency.ambulance import send_ambulance_call_request
from typing import Annotated
from langgraph.prebuilt import InjectedState
from langchain_core.messages import AIMessage, HumanMessage

import time
load_dotenv()

# ============================================================
# Load Embedding Model (Loaded Once)
# ============================================================

try:
    embeddings = HuggingFaceEmbeddings(
        model_name="sentence-transformers/all-MiniLM-L6-v2"
    )
except Exception as e:
    try:
        from langchain_community.embeddings import FastEmbedEmbeddings
        embeddings = FastEmbedEmbeddings()
    except Exception:
        embeddings = None

# ============================================================
# Retriever Loader (Safe with Auto-Creation if missing)
# ============================================================

def get_retriever(index_path: str, default_knowledge: str):
    faiss_file = os.path.join(index_path, "index.faiss")
    if os.path.exists(index_path) and os.path.exists(faiss_file):
        vectorstore = FAISS.load_local(
            index_path,
            embeddings,
            allow_dangerous_deserialization=True
        )
    else:
        # Auto-create missing FAISS index directory & initial knowledge
        os.makedirs(index_path, exist_ok=True)
        vectorstore = FAISS.from_texts([default_knowledge], embeddings)
        vectorstore.save_local(index_path)

    return vectorstore.as_retriever(
        search_kwargs={"k": 5}
    )

# ============================================================
# Load FAISS Indexes
# ============================================================

heart_retriever = get_retriever(
    "indexes/heart_index",
    "Cardiovascular disease guidelines: Chest pain on exertion can indicate myocardial ischemia. Monitor BP and cardiac risks."
)

medication_retriever = get_retriever(
    "indexes/medication_index",
    "Clinical pharmacology guidelines: Aspirin 325mg chewable for acute cardiac triage if no contraindications. Monitor drug interactions."
)

# ============================================================
# Helper: Format Document Chunks with Source Citations
# ============================================================

def format_docs_with_citations(docs) -> str:
    if not docs:
        return "No relevant information found."
    
    formatted_chunks = []
    for doc in docs:
        source_file = doc.metadata.get("source_filename")
        if not source_file and "source" in doc.metadata:
            source_file = os.path.basename(doc.metadata["source"])
        if not source_file:
            source_file = "Clinical Guidelines Document"
            
        page = doc.metadata.get("page")
        page_str = f", Page {page + 1}" if page is not None else ""
        
        citation = f"[Source: {source_file}{page_str}]"
        formatted_chunks.append(f"{doc.page_content}\n--- {citation}")
        
    return "\n\n".join(formatted_chunks)

from pydantic import BaseModel, Field

# ============================================================
# Tool Input Schemas (Guarantees compliance with Groq API)
# ============================================================

class SearchInput(BaseModel):
    query: str = Field(description="The search query string to look up in medical guidelines or on the web.")

class LocationInput(BaseModel):
    location: str = Field(default="me", description="The city name, area, or 'me' to locate nearby emergency hospitals.")

class SessionInput(BaseModel):
    session_id: str = Field(description="The unique patient session ID string.")

# ============================================================
# Heart Tool
# ============================================================

@tool(args_schema=SearchInput)
def search_heart_docs(query: str) -> str:
    """
    Search cardiovascular and heart disease documents.
    """
    start = time.time()
    docs = heart_retriever.invoke(query)
    print(f"Heart Retriever took: {time.time() - start:.2f} seconds")
    print(f"Retrieved {len(docs)} documents")
    return format_docs_with_citations(docs)

# ============================================================
# Medication Tool
# ============================================================

@tool(args_schema=SearchInput)
def search_medication_docs(query: str) -> str:
    """
    Search medication guidelines, dosage, interactions, contraindications and side effects.
    """
    docs = medication_retriever.invoke(query)
    return format_docs_with_citations(docs)

# ============================================================
# Web Search Tool (Lightweight Schema)
# ============================================================

@tool(args_schema=SearchInput)
def web_search_medical(query: str) -> str:
    """
    Search the web for medical guidelines, articles, and general health information.
    """
    try:
        from tavily import TavilyClient
        client = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))
        res = client.search(query=query, max_results=3)
        results = res.get("results", [])
        if not results:
            return "No web search results found."
        formatted = []
        for r in results:
            formatted.append(f"Title: {r.get('title')}\nSnippet: {r.get('content')}\nURL: {r.get('url')}")
        return "\n\n".join(formatted)
    except Exception as e:
        return f"Web search error: {e}"

# ============================================================
# Report Generator Tool
# ============================================================

@tool(args_schema=SessionInput)
def generate_health_report_card(session_id: str) -> str:
    """
    Generate and retrieve the complete clinical Health Report Card for the patient session.
    """
    try:
        try:
            from backend.report_generator import HealthReportGenerator
        except ImportError:

            from backend.report_generator import HealthReportGenerator
        generator = HealthReportGenerator()
        res = generator.generate_report(session_id)
        return res.get("report_markdown", "Report generated successfully.")
    except Exception as e:
        return f"Error generating health report card: {e}"

# ============================================================
# Google Maps Hospital Finder Tool
# ============================================================

# ============================================================
# Emergency Hospital Finder Tool (Telegram GPS -> Top 3 -> Google Maps)
# ============================================================

import html
import requests
import webbrowser
from math import radians, cos, sin, asin, sqrt
import os, json, time          # add json

# --- CONFIGURATION ---
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
GOOGLE_MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY")  # optional, most accurate

SEARCH_RADII_M = [5000, 15000, 30000, 60000]   # expand until >= 3 hospitals found
MAX_FALLBACK_KM = 40                            # offline cache only used if this close
OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
EXCLUDE_KEYWORDS = ["eye", "dental", "dentist", "vet", "veterinary", "physio",
                    "homeopath", "homoeopath", "ayurved", "diagnostic", "pathology"]
HTTP_HEADERS = {"User-Agent": "EmergencyHealthcareLocator/8.0 (healthcare-agent)"}

EMERGENCY_HOSPITALS_FALLBACK = [
    {"name": "Barasat Government Medical College & Hospital", "lat": 22.7233, "lon": 88.4812},
    {"name": "GNRC Medical Barasat", "lat": 22.7110, "lon": 88.5190},
    {"name": "New Sebayan Nursing Home And Diagnostic Centre", "lat": 22.7201, "lon": 88.4855},
    {"name": "Aditya Nursing Home", "lat": 22.7050, "lon": 88.4730},
    # Add Kolkata hospitals here if you want a better offline cache, e.g.:
    {"name": "SSKM Hospital (IPGMER)", "lat": 22.5390, "lon": 88.3440},
    {"name": "Medical College Kolkata", "lat": 22.5745, "lon": 88.3637},
    {"name": "RG Kar Medical College & Hospital", "lat": 22.6039, "lon": 88.3768},
    {"name": "Calcutta National Medical College", "lat": 22.5560, "lon": 88.3720},
]


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in km."""
    R = 6371.0
    dlat, dlon = radians(lat2 - lat1), radians(lon2 - lon1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return R * 2 * asin(sqrt(a))


def _tg(method: str, **payload):
    """Safe Telegram API call (never raises)."""
    try:
        r = requests.post(f"https://api.telegram.org/bot{TOKEN}/{method}", json=payload, timeout=15)
        return r.json()
    except Exception as e:
        print(f"⚠️ Telegram {method} failed: {e}")
        return {}


def _maps_route_url(lat1, lon1, lat2, lon2) -> str:
    return (
        "https://www.google.com/maps/dir/?api=1"
        f"&origin={lat1},{lon1}&destination={lat2},{lon2}&travelmode=driving"
    )


def _is_valid_name(name: str) -> bool:
    n = (name or "").lower()
    return bool(n) and not any(kw in n for kw in EXCLUDE_KEYWORDS)


def _dedupe_and_sort(hospitals: list) -> list:
    seen, unique = set(), []
    for h in sorted(hospitals, key=lambda x: x["distance"]):
        key = h["name"].strip().lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(h)
    return unique


# ---------- Source 1: Google Places (optional, best accuracy) ----------
def _search_google_places(lat, lon) -> list:
    if not GOOGLE_MAPS_API_KEY:
        return []
    try:
        r = requests.get(
            "https://maps.googleapis.com/maps/api/place/nearbysearch/json",
            params={"location": f"{lat},{lon}", "rankby": "distance",
                    "type": "hospital", "key": GOOGLE_MAPS_API_KEY},
            timeout=10,
        ).json()
        out = []
        for p in r.get("results", []):
            name = p.get("name")
            loc = p.get("geometry", {}).get("location", {})
            if not _is_valid_name(name) or "lat" not in loc:
                continue
            out.append({"name": name, "lat": loc["lat"], "lon": loc["lng"],
                        "distance": haversine_distance(lat, lon, loc["lat"], loc["lng"])})
        return out
    except Exception as e:
        print(f"⚠️ Google Places failed: {e}")
        return []


# ---------- Source 2: OpenStreetMap Overpass (expanding radius) ----------
def _query_overpass(lat, lon, radius_m):
    """Returns list of elements, or None if every mirror failed."""
    query = f"""
    [out:json][timeout:25];
    (
      nwr["amenity"="hospital"](around:{radius_m},{lat},{lon});
      nwr["healthcare"="hospital"](around:{radius_m},{lat},{lon});
    );
    out center tags;
    """
    for url in OVERPASS_ENDPOINTS:
        try:
            res = requests.post(url, data={"data": query}, headers=HTTP_HEADERS, timeout=30)
            if res.status_code == 200:
                return res.json().get("elements", [])
            print(f"⚠️ Overpass {url} -> HTTP {res.status_code}")
        except Exception as e:
            print(f"⚠️ Overpass {url} failed: {e}")
    return None


def _search_osm(lat, lon) -> list:
    hospitals = []
    for radius in SEARCH_RADII_M:
        elements = _query_overpass(lat, lon, radius)
        if elements is None:        # all mirrors down -> stop, try next source
            break
        hospitals = []
        for el in elements:
            tags = el.get("tags", {})
            name = tags.get("name") or tags.get("name:en")
            if not _is_valid_name(name):
                continue
            if el.get("type") == "node":
                h_lat, h_lon = el.get("lat"), el.get("lon")
            else:
                c = el.get("center", {})
                h_lat, h_lon = c.get("lat"), c.get("lon")
            if h_lat is None or h_lon is None:
                continue
            hospitals.append({"name": name, "lat": h_lat, "lon": h_lon,
                              "distance": haversine_distance(lat, lon, h_lat, h_lon)})
        hospitals = _dedupe_and_sort(hospitals)
        print(f"🔎 OSM radius {radius/1000:.0f} km -> {len(hospitals)} hospitals")
        if len(hospitals) >= 3:
            break
    return hospitals


# ---------- Source 3: Nominatim text search ----------
def _search_nominatim(lat, lon) -> list:
    try:
        d = 0.4  # ~44 km box around user
        r = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": "hospital", "format": "jsonv2", "limit": 30, "bounded": 1,
                    "viewbox": f"{lon-d},{lat+d},{lon+d},{lat-d}"},
            headers=HTTP_HEADERS, timeout=15,
        ).json()
        out = []
        for p in r:
            name = p.get("name") or p.get("display_name", "").split(",")[0]
            if not _is_valid_name(name):
                continue
            h_lat, h_lon = float(p["lat"]), float(p["lon"])
            out.append({"name": name, "lat": h_lat, "lon": h_lon,
                        "distance": haversine_distance(lat, lon, h_lat, h_lon)})
        return out
    except Exception as e:
        print(f"⚠️ Nominatim failed: {e}")
        return []


# ---------- Source 4: Offline cache (ONLY if actually nearby) ----------
def _search_fallback(lat, lon) -> list:
    out = []
    for f in EMERGENCY_HOSPITALS_FALLBACK:
        dist = haversine_distance(lat, lon, f["lat"], f["lon"])
        if dist <= MAX_FALLBACK_KM:
            out.append({"name": f["name"], "lat": f["lat"], "lon": f["lon"], "distance": dist})
    return out


def _wait_for_location(timeout_s: int = 90):
    """Ask user for GPS via Telegram and wait. Returns (lat, lon) or (None, None)."""
    # Skip all old updates so we never reuse stale GPS data
    offset = 0
    try:
        last = requests.get(
            f"https://api.telegram.org/bot{TOKEN}/getUpdates",
            params={"offset": -1}, timeout=10,
        ).json()
        if last.get("ok") and last.get("result"):
            offset = last["result"][-1]["update_id"] + 1
    except Exception:
        pass

    request_ts = int(time.time())
    _tg(
        "sendMessage",
        chat_id=CHAT_ID,
        text="🚨 <b>Emergency Hospital Locator</b> 🚨\n\nTap the button below to share your <b>live GPS location</b> "
             "from your phone. For best accuracy, send it from the phone (not Telegram Desktop) with GPS on.",
        parse_mode="HTML",
        reply_markup={
            "keyboard": [[{"text": "📍 Send My Exact GPS Location", "request_location": True}]],
            "resize_keyboard": True,
            "one_time_keyboard": True,
        },
    )

    print("\n⏳ Waiting for you to tap 'Send My Exact GPS Location' in Telegram...")
    print("   👉 Press Ctrl+C to cancel.\n")

    start = time.time()
    try:
        while time.time() - start < timeout_s:
            try:
                resp = requests.get(
                    f"https://api.telegram.org/bot{TOKEN}/getUpdates",
                    params={"offset": offset, "timeout": 10,
                            "allowed_updates": json.dumps(["message", "edited_message"])},
                    timeout=20,
                ).json()
            except Exception:
                time.sleep(1)
                continue

            if not resp.get("ok"):
                print(f"⚠️ getUpdates error: {resp.get('description')}  "
                      "(if 409: a webhook is set or another bot instance is polling)")
                time.sleep(2)
                continue

            for update in resp.get("result", []):
                offset = update["update_id"] + 1
                msg = update.get("message") or update.get("edited_message") or {}
                if "location" in msg and msg.get("date", 0) >= request_ts - 5:
                    loc = msg["location"]
                    acc = loc.get("horizontal_accuracy")
                    print(f"📡 GPS received: {loc['latitude']}, {loc['longitude']}"
                          + (f" (±{acc} m)" if acc else ""))
                    return loc["latitude"], loc["longitude"]
    except KeyboardInterrupt:
        print("\n🛑 Manual override: canceled hospital search.")
        _tg("sendMessage", chat_id=CHAT_ID, text="🛑 Location request canceled by user.")
        return "CANCELED", None

    return None, None


@tool
def find_nearest_hospitals() -> str:
    """
    Call this tool when the user asks to find nearby hospitals or emergency map routes.
    It asks the user to share GPS location via Telegram, finds the 3 closest hospitals,
    opens Google Maps directions to the closest one, and sends all 3 routes to Telegram.
    """
    if not TOKEN or not CHAT_ID:
        return "❌ Action Failed: TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not configured."

    # 1. Get GPS
    user_lat, user_lon = _wait_for_location(timeout_s=90)
    if user_lat == "CANCELED":
        return "❌ Action Failed: The user manually aborted the GPS request."
    if user_lat is None or user_lon is None:
        return "❌ Action Failed: The user did not share a location within 90 seconds."

    _tg("sendMessage", chat_id=CHAT_ID, parse_mode="HTML",
        text=f"✅ GPS locked (<code>{user_lat:.5f}, {user_lon:.5f}</code>). Searching nearby hospitals...")

    # 2. Search through sources until we have at least 3 results
    hospitals, source = [], ""
    for label, fn in [
        ("Google Places", _search_google_places),
        ("OpenStreetMap Live Database", _search_osm),
        ("OpenStreetMap Nominatim", _search_nominatim),
        ("Offline Regional Cache", _search_fallback),
    ]:
        found = _dedupe_and_sort(fn(user_lat, user_lon))
        if found and (len(found) >= 3 or not hospitals):
            hospitals, source = found, label
        if len(hospitals) >= 3:
            break

    if not hospitals:
        _tg("sendMessage", chat_id=CHAT_ID,
            text="❌ Could not find hospitals near your location. Please call your local emergency number (112 in India).")
        return ("No hospitals could be found near the user's GPS location "
                f"({user_lat}, {user_lon}). Advise calling 112 immediately.")

    top3 = hospitals[:3]

    # 3. Open Google Maps route to the closest hospital
    best = top3[0]
    best_url = _maps_route_url(user_lat, user_lon, best["lat"], best["lon"])
    print("\n" + "=" * 50)
    print("🚨 NEW EMERGENCY LOCATION RECEIVED 🚨")
    print(f"User: {user_lat}, {user_lon}   |   Source: {source}")
    print("=" * 50)
    try:
        webbrowser.open(best_url, new=2)
        print(f"🚀 Opened Google Maps route to: {best['name']}")
    except Exception as e:
        print(f"⚠️ Failed to open browser: {e}")

    # 4. Build Telegram reply (HTML mode => safe with any hospital name)
    msg = f"🏥 <b>TOP 3 CLOSEST HOSPITALS</b>\n<i>Source: {html.escape(source)}</i>\n\n"
    keyboard = []
    print("\n📍 --- TOP 3 HOSPITALS ---")
    for i, h in enumerate(top3, 1):
        url = _maps_route_url(user_lat, user_lon, h["lat"], h["lon"])
        marker = " 🌟 (opened on laptop)" if i == 1 else ""
        msg += f"<b>{i}. {html.escape(h['name'])}</b>{marker}\n📍 {h['distance']:.2f} km away\n\n"
        short = h["name"][:28] + "..." if len(h["name"]) > 28 else h["name"]
        keyboard.append([{"text": f"🗺️ Route to {short}", "url": url}])
        print(f"{i}. {h['name']} ({h['distance']:.2f} km)\n   {url}")
    print("=" * 50 + "\n")

    _tg("sendMessage", chat_id=CHAT_ID, text=msg, parse_mode="HTML",
        reply_markup={"inline_keyboard": keyboard}, disable_web_page_preview=True)

    # 5. Summary for the LangChain agent
    summary = "; ".join(f"{i}. {h['name']} ({h['distance']:.2f} km)" for i, h in enumerate(top3, 1))
    return (f"Success! User GPS: ({user_lat}, {user_lon}). Top 3 nearest hospitals via {source}: {summary}. "
            f"Google Maps route to {best['name']} opened on the laptop, and all 3 routes sent to Telegram.")

# ============================================================
# Ambulance Request Tool — Emergency Agent Only
# ============================================================

@tool
def request_ambulance(
    state: Annotated[dict, InjectedState]
) -> str:
    """
    Send an ambulance-call notification only after the user has
    explicitly confirmed the request using CONFIRM AMBULANCE.
    """

    messages = state.get("messages", [])

    # Find the latest message written by the user.
    latest_user_index = next(
        (
            i
            for i in range(len(messages) - 1, -1, -1)
            if isinstance(messages[i], HumanMessage)
        ),
        None,
    )

    if latest_user_index is None:
        return "Ambulance request denied: no user confirmation found."

    user_text = messages[latest_user_index].content

    # Require an explicit confirmation phrase.
    if not isinstance(user_text, str):
        return "Ambulance request denied: confirmation was not recognized."

    if user_text.strip().upper() != "CONFIRM AMBULANCE":
        return (
            "Ambulance request not triggered. "
            "The user must explicitly confirm the request."
        )

    # Confirm the assistant previously requested this exact confirmation.
    previous_assistant = next(
        (
            messages[i]
            for i in range(latest_user_index - 1, -1, -1)
            if isinstance(messages[i], AIMessage)
        ),
        None,
    )

    previous_text = (
        previous_assistant.content.lower()
        if previous_assistant
        and isinstance(previous_assistant.content, str)
        else ""
    )

    if not (
        "confirm ambulance" in previous_text
        and "reply" in previous_text
        and ("dialler" in previous_text or "dialer" in previous_text)
    ):
        return (
            "Ambulance request denied: the required confirmation "
            "prompt was not found."
        )

    # Only now send the Telegram notification.
    result = send_ambulance_call_request()

    if result.get("success"):
        return result["message"]

    return result.get(
        "message",
        "Could not send the ambulance-call notification.",
    )
# ============================================================
# Tool Collections
# ============================================================

heart_tools = [
    search_heart_docs,
    web_search_medical,
    generate_health_report_card,
    find_nearest_hospitals
]

medication_tools = [
    search_medication_docs,
    web_search_medical,
    generate_health_report_card
]

emergency_tools = [
    web_search_medical,
    find_nearest_hospitals,
    request_ambulance,
]

general_tools = [
    web_search_medical,
    search_medication_docs,
    generate_health_report_card,
    find_nearest_hospitals
]