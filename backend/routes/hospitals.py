import asyncio
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter

router = APIRouter()

_executor = ThreadPoolExecutor(max_workers=2)


def _run_hospital_finder() -> str:
    """
    Invoke the EXACT existing find_nearest_hospitals tool from tools.py.
    This sends a Telegram GPS request to the user's phone, waits for them
    to tap "Send Location", queries OpenStreetMap, and returns results.
    Blocking call (up to 60 second timeout) — runs in a thread.
    """
    from backend.tools import find_nearest_hospitals
    return find_nearest_hospitals.invoke("")


@router.post("/api/hospitals/find")
async def find_hospitals():
    """
    Trigger the Telegram GPS hospital finder.
    
    Flow:
    1. Sends a location-request keyboard to the user's Telegram
    2. Waits for the user to tap "Send My Exact GPS Location" on their phone
    3. Queries OpenStreetMap Overpass API for nearby hospitals
    4. Opens Google Maps route on the laptop browser
    5. Returns the result string with hospital names, distances, and map links
    
    This preserves the EXACT same flow as the CLI — including the Telegram bot,
    browser auto-launch, and fallback hospital database.
    
    Timeout: 60 seconds (same as CLI).
    """
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(_executor, _run_hospital_finder)
    return {"result": result}
