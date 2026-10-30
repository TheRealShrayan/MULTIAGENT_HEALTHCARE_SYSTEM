"""
Voice endpoints — STT (Faster-Whisper) and TTS (Edge-TTS).

STT: Uses the SAME STTEngine from voice/stt.py (Faster-Whisper with medical prompt).
     Browser records audio → uploads to /api/stt → backend transcribes → returns text.

TTS: Uses edge_tts (same library as voice/tts.py StreamingTTS).
     Frontend sends text → backend generates MP3 → returns audio stream.
"""

import asyncio
import os
import tempfile
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, Request, UploadFile, File, HTTPException
from fastapi.responses import StreamingResponse

import edge_tts

from backend.schemas import TTSRequest, STTResponse

router = APIRouter()

_executor = ThreadPoolExecutor(max_workers=2)


# ============================================================
# STT — Speech-to-Text (Faster-Whisper, same as CLI)
# ============================================================

def _transcribe_audio_file(stt_engine, audio_bytes: bytes) -> str:
    """
    Transcribe uploaded audio using the SAME Faster-Whisper model and medical prompt
    as the CLI's STTEngine. Accepts any audio format (webm, wav, ogg, mp3) because
    Faster-Whisper uses ffmpeg internally for decoding.
    """
    # Save uploaded audio to a temp file
    with tempfile.NamedTemporaryFile(delete=False, suffix=".webm") as tf:
        tf.write(audio_bytes)
        temp_path = tf.name

    try:
        # Use the SAME model instance and config as STTEngine.transcribe()
        segments, info = stt_engine.model.transcribe(
            temp_path,
            beam_size=5,
            initial_prompt=stt_engine.medical_prompt,
            condition_on_previous_text=False,
        )
        transcript = " ".join([segment.text for segment in segments]).strip()
        return transcript
    finally:
        if os.path.exists(temp_path):
            os.unlink(temp_path)


@router.post("/api/stt", response_model=STTResponse)
async def speech_to_text(request: Request, audio: UploadFile = File(...)):
    """
    Transcribe audio to text using the server's Faster-Whisper model.
    
    The browser records audio via MediaRecorder API and uploads it here.
    The backend runs it through the exact same STTEngine (Faster-Whisper base model
    with medical terminology prompt) used by the CLI.
    
    Accepts: webm, wav, ogg, mp3 — any format ffmpeg can decode.
    Returns: { "text": "transcribed text" }
    """
    stt_engine = request.app.state.stt_engine

    if not stt_engine:
        raise HTTPException(status_code=503, detail="STT engine not initialized")

    audio_bytes = await audio.read()

    if len(audio_bytes) < 100:
        return STTResponse(text="")

    loop = asyncio.get_event_loop()
    text = await loop.run_in_executor(
        _executor,
        _transcribe_audio_file,
        stt_engine,
        audio_bytes,
    )

    return STTResponse(text=text)


# ============================================================
# TTS — Text-to-Speech (Edge-TTS, same as CLI)
# ============================================================

@router.post("/api/tts")
async def text_to_speech(req: TTSRequest):
    """
    Generate speech audio from text using Edge-TTS.
    
    Uses the same voice (en-US-AriaNeural) and rate (+30%) as the CLI's StreamingTTS.
    Returns an MP3 audio stream that the browser can play directly.
    """
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Empty text")

    voice = "en-US-AriaNeural"
    rate = "+30%"

    communicate = edge_tts.Communicate(req.text, voice, rate=rate)

    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tf:
        temp_path = tf.name  
    try:
        await communicate.save(temp_path)
    except Exception as e:
        print(f"[TTS ERROR] {type(e).__name__}: {e}", flush=True)

        if os.path.exists(temp_path):
            os.unlink(temp_path)

        raise HTTPException(
            status_code=500,
            detail=f"TTS generation failed: {type(e).__name__}: {e}",
        )


    def _stream_and_cleanup():
        try:
            with open(temp_path, "rb") as f:
                yield from iter(lambda: f.read(8192), b"")
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    return StreamingResponse(
        _stream_and_cleanup(),
        media_type="audio/mpeg",
        headers={"Content-Disposition": "inline; filename=speech.mp3"},
    )
