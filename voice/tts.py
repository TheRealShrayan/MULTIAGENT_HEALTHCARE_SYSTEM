# voice/tts.py
import asyncio
import io
import threading
import edge_tts
import pygame

class StreamingTTS:
    def __init__(self):
        print("Initializing Cloud Neural TTS (Ultra-Fast & Auto-Interrupt)...")
        pygame.mixer.init()
        self.voice = "en-US-AriaNeural" 
        self.speech_rate = "+20%" 
        
        # This ID ensures old speech is perfectly cut off when new text arrives
        self._current_req_id = 0  
        self._buffer = None  # Holds audio in RAM instead of hard drive

    def speak(self, text: str):
        """
        Triggers TTS instantly. If it is already speaking old text, 
        it immediately stops the old audio and speaks this new text.
        """
        if not text or not text.strip():
            return

        # 1. Update ID to immediately cancel any previous running threads
        self._current_req_id += 1
        req_id = self._current_req_id
        
        # 2. Stop ongoing audio instantly on the speakers
        try:
            pygame.mixer.music.stop()
        except Exception:
            pass

        # 3. Launch new background thread for the latest text
        threading.Thread(target=self._run_async_speech, args=(text, req_id), daemon=True).start()

    def _run_async_speech(self, text: str, req_id: int):
        asyncio.run(self._generate_and_play(text, req_id))

    async def _generate_and_play(self, text: str, req_id: int):
        # If a newer request came in before we even started, abort
        if req_id != self._current_req_id:
            return

        communicate = edge_tts.Communicate(text, self.voice, rate=self.speech_rate)
        temp_buffer = io.BytesIO()

        try:
            # Stream data straight to RAM (Lightning fast, NO disk I/O delay)
            async for chunk in communicate.stream():
                # Check for interruption mid-download
                if req_id != self._current_req_id:
                    return 
                if chunk["type"] == "audio":
                    temp_buffer.write(chunk["data"])

            # Final check before playing
            if req_id != self._current_req_id or temp_buffer.tell() == 0:
                return

            # Prepare RAM buffer for reading
            temp_buffer.seek(0)
            self._buffer = temp_buffer  # Store globally to prevent memory wipe

            # Load and play the RAM buffer instantly
            pygame.mixer.music.stop()
            pygame.mixer.music.load(self._buffer)
            pygame.mixer.music.play()

            # Keep thread alive while playing, but monitor for new incoming text
            while pygame.mixer.music.get_busy():
                # If ID changed while playing, a new text arrived! Stop immediately.
                if req_id != self._current_req_id:
                    pygame.mixer.music.stop()
                    break
                await asyncio.sleep(0.05)

        except Exception as e:
            print(f"TTS Error: {e}")

    def stop_playback(self):
        """Immediately halts speech manually."""
        self._current_req_id += 1
        try:
            pygame.mixer.music.stop()
        except Exception:
            pass