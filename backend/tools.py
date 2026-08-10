import os
from dotenv import load_dotenv

from langchain_core.tools import tool
from langchain_tavily import TavilySearch
from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings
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
        search_kwargs={"k": 3}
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
        from report_generator import HealthReportGenerator
        generator = HealthReportGenerator()
        res = generator.generate_report(session_id)
        return res.get("report_markdown", "Report generated successfully.")
    except Exception as e:
        return f"Error generating health report card: {e}"

# ============================================================
# Google Maps Hospital Finder Tool
# ============================================================

import os
import time
import requests
import webbrowser
from math import radians, cos, sin, asin, sqrt
from langchain_core.tools import tool

# --- CONFIGURATION ---
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")  # Your active Bot Token
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")  # Replace with your numeric Telegram Chat ID
# ---------------------

def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculates great-circle distance between two GPS coordinates in kilometers."""
    R = 6371.0
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat / 2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2)**2
    return R * (2 * asin(sqrt(a)))

# Embedded Local Geospatial Database
EMERGENCY_HOSPITALS_FALLBACK = [
    {
        "name": "Barasat Government Medical College & Hospital",
        "address": "K.N.C. Road, Barasat, West Bengal 700124",
        "lat": 22.7233, "lon": 88.4812
    },
    {
        "name": "GNRC Medical Barasat",
        "address": "Kolkata - Basirhat Rd, Kadambagachi, West Bengal 700125",
        "lat": 22.7110, "lon": 88.5190
    },
    {
        "name": "New Sebayan Nursing Home And Diagnostic Centre",
        "address": "Champadali More, Barasat",
        "lat": 22.7201, "lon": 88.4855
    },
    {
        "name": "Aditya Nursing Home",
        "address": "Nabapally, Barasat, West Bengal",
        "lat": 22.7050, "lon": 88.4730
    }
]

@tool
def find_nearest_hospitals() -> str:
    """
    Call this tool when the user asks to find nearby hospitals or emergency map routes.
    It will ping the user's Telegram app to get their exact GPS location, run the OSM query,
    and open the route on their laptop.
    """
    send_url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    updates_url = f"https://api.telegram.org/bot{TOKEN}/getUpdates"
    
    # 1. Clear out any old Telegram messages so we don't use stale GPS data
    try:
        init_updates = requests.get(updates_url).json()
        offset = init_updates["result"][-1]["update_id"] + 1 if (init_updates.get("ok") and init_updates["result"]) else 0
    except:
        offset = 0

    # 2. Send Location Request to Telegram
    payload = {
        "chat_id": CHAT_ID,
        "text": "🚨 **Emergency Hospital Locator** 🚨\n\nTap the button below on your phone. This will compute your exact location and instantly launch the route on your laptop screen.",
        "parse_mode": "Markdown",
        "reply_markup": {
            "keyboard": [[{"text": "📍 Send My Exact GPS Location", "request_location": True}]],
            "resize_keyboard": True,
            "one_time_keyboard": True
        }
    }
    requests.post(send_url, json=payload)
    
    # 3. Wait for User to Tap the Button (60 second timeout)
    # 3. Wait for User to Tap the Button (60 second timeout)
    print("\n⏳ [AI Tool] Sent request to Telegram. Waiting for user to tap 'Send Location' on phone...")
    print("   👉 PRESS 'Ctrl+C' TO CANCEL THIS SEARCH AND CONTINUE CHATTING.\n")
    
    user_lat, user_lon = None, None
    start_time = time.time()
    
    try:
        while time.time() - start_time < 60:
            try:
                resp = requests.get(f"{updates_url}?offset={offset}&timeout=5").json()
                if resp.get("ok") and resp["result"]:
                    for update in resp["result"]:
                        offset = update["update_id"] + 1
                        msg = update.get("message", {})
                        if "location" in msg:
                            user_lat = msg["location"]["latitude"]
                            user_lon = msg["location"]["longitude"]
                            break
                if user_lat and user_lon:
                    break
            except Exception:
                pass
            
            time.sleep(1) # This blocks the thread, but can be interrupted by Ctrl+C
            
    except KeyboardInterrupt:
        # This catches the manual Ctrl+C stop command
        print("\n🛑 Manual Override: Canceled hospital search.")
        requests.post(send_url, json={"chat_id": CHAT_ID, "text": "🛑 Location request canceled by user."})
        return "❌ Action Failed: The user manually aborted the GPS request to continue chatting."
        
    if not user_lat or not user_lon:
        return "❌ Action Failed: The user did not tap the location button within 60 seconds."

    # 4. Notify Telegram that GPS is locked
    requests.post(send_url, json={"chat_id": CHAT_ID, "text": f"✅ GPS Locked (`{user_lat}, {user_lon}`). Searching nearby facilities...", "parse_mode": "Markdown"})

    # 5. EXACT OpenStreetMap API Logic from your original script
    hospitals = []
    success_source = ""
    api_response = None

    overpass_query = f"""
    [out:json][timeout:8];
    nwr["amenity"="hospital"](around:5000,{user_lat},{user_lon});
    out center;
    """
    
    overpass_endpoints = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.private.coffee/api/interpreter"
    ]
    
    headers = {"User-Agent": "EmergencyHealthcareLocator/7.0"}

    for url in overpass_endpoints:
        try:
            res = requests.post(url, data={'data': overpass_query}, headers=headers, timeout=6)
            if res.status_code == 200:
                api_response = res
                success_source = "OpenStreetMap Live Database"
                break
        except Exception:
            continue

    if api_response:
        try:
            data = api_response.json()
            for element in data.get('elements', []):
                tags = element.get('tags', {})
                name = tags.get('name')
                
                # EXACT filter from your code
                if not name or any(kw in name.lower() for kw in ["eye", "dental", "vet", "physio", "homeopathy", "clinic"]):
                    continue
                
                # Handle node vs ways/relations coordinates
                if element.get('type') == 'node':
                    h_lat = element.get('lat')
                    h_lon = element.get('lon')
                else:
                    h_lat = element.get('center', {}).get('lat')
                    h_lon = element.get('center', {}).get('lon')
                
                if h_lat and h_lon:
                    distance = haversine_distance(user_lat, user_lon, h_lat, h_lon)
                    hospitals.append({"name": name, "distance": distance, "lat": h_lat, "lon": h_lon})
        except Exception as e:
            print(f"Error parsing OSM JSON: {e}")

    # 6. Fallback Database if API fails
    if not hospitals:
        success_source = "Verified Regional Emergency Cache (Offline Safe)"
        for facility in EMERGENCY_HOSPITALS_FALLBACK:
            distance = haversine_distance(user_lat, user_lon, facility["lat"], facility["lon"])
            hospitals.append({
                "name": facility["name"],
                "distance": distance,
                "lat": facility["lat"],
                "lon": facility["lon"]
            })

    # Sort by closest proximity
    hospitals.sort(key=lambda x: x["distance"])

    if not hospitals:
        requests.post(send_url, json={"chat_id": CHAT_ID, "text": "❌ No emergency facilities found in your radius."})
        return "No facilities found."

    # 7. Browser Launch
    top_hospital = hospitals[0]
    top_routing_url = f"https://www.google.com/maps/dir/{user_lat},{user_lon}/{top_hospital['lat']},{top_hospital['lon']}"

    # --- TERMINAL LOGGING START ---
    print("\n" + "="*50)
    print("🚨 NEW EMERGENCY LOCATION RECEIVED 🚨")
    print(f"User Coordinates: {user_lat}, {user_lon}")
    print("="*50)

    try:
        webbrowser.open(top_routing_url, new=2)
        print(f"🚀 Auto-launched browser for: {top_hospital['name']}")
    except Exception as e:
        print(f"⚠️ Failed to launch local browser: {e}")

    # 8. Build Message and Send Back to Telegram
    reply_message = f"🏥 **TOP 3 CLOSEST HOSPITALS:**\n*Source: {success_source}*\n\n"
    inline_keyboard = []
    
    print("\n📍 --- TOP 3 HOSPITAL MAP LINKS --- 📍")
    
    for i, h in enumerate(hospitals[:3], 1):
        routing_url = f"https://www.google.com/maps/dir/{user_lat},{user_lon}/{h['lat']},{h['lon']}"
        marker = " 🌟 [AUTO-OPENED ON LAPTOP]" if i == 1 else ""
        
        # Add to text message
        reply_message += (
            f"**{i}. {h['name']}**{marker}\n"
            f"📍 Distance: {h['distance']:.2f} km\n\n"
        )
        
        # Add Inline Keyboard Button
        short_name = h['name'][:28] + "..." if len(h['name']) > 28 else h['name']
        inline_keyboard.append([{"text": f"🗺️ Route to {short_name}", "url": routing_url}])
        
        # Print to Terminal
        print(f"{i}. {h['name']} ({h['distance']:.2f} km)")
        print(f"   Link: {routing_url}\n")
        
    print("==================================================\n")

    # Send final Telegram message
    final_payload = {
        "chat_id": CHAT_ID,
        "text": reply_message,
        "parse_mode": "Markdown",
        "reply_markup": {"inline_keyboard": inline_keyboard},
        "disable_web_page_preview": True
    }
    requests.post(send_url, json=final_payload)

    # 9. Return success summary to LangChain Agent
    return (
        f"Success! I fetched the user's GPS location ({user_lat}, {user_lon}), "
        f"found {len(hospitals)} hospitals, opened the route to {top_hospital['name']} "
        f"on the laptop browser, and sent the top 3 map links back to their Telegram."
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
    find_nearest_hospitals
]

general_tools = [
    web_search_medical,
    generate_health_report_card,
    find_nearest_hospitals
]