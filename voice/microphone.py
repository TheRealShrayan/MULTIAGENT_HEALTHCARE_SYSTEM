# voice/microphone.py
import queue
import numpy as np
import sounddevice as sd
import torch
import warnings
from voice.config import SAMPLE_RATE, CHUNK_SIZE, VAD_THRESHOLD, SILENCE_DURATION

# Suppress PyTorch UserWarnings for cleaner terminal
warnings.filterwarnings("ignore", category=UserWarning)

class VADMicrophone:
    def __init__(self):
        print("Loading Silero VAD...")
        self.model, utils = torch.hub.load(repo_or_dir='snakers4/silero-vad', model='silero_vad', trust_repo=True)
        self.q = queue.Queue()

    def _callback(self, indata, frames, time, status):
        """Pushes mic chunks to the queue."""
        self.q.put(indata.copy())

    def listen(self):
        """Blocks and listens until 0.8s of silence is detected after speech."""
        # Clear any leftover audio chunks from previous turns
        while not self.q.empty():
            try:
                self.q.get_nowait()
            except queue.Empty:
                break

        print("\n🎙️ Listening... (Speak now, auto-stops when you finish)")
        
        stream = sd.InputStream(
            samplerate=SAMPLE_RATE, 
            channels=1, 
            dtype='float32', 
            blocksize=512, 
            callback=self._callback
        )
        
        audio_buffer = []
        silence_frames = 0
        max_silence_frames = int((SAMPLE_RATE / CHUNK_SIZE) * SILENCE_DURATION)
        has_spoken = False

        with stream:
            while True:
                chunk = self.q.get()
                audio_buffer.append(chunk)
                
                tensor_chunk = torch.from_numpy(chunk.squeeze())
                speech_prob = self.model(tensor_chunk, SAMPLE_RATE).item()
                
                # Speech detected
                if speech_prob > VAD_THRESHOLD:
                    has_spoken = True
                    silence_frames = 0
                elif has_spoken:
                    # Count silence only after the user has begun speaking
                    silence_frames += 1
                    
                # Stop recording once speech has occurred and silence duration is met
                if has_spoken and silence_frames > max_silence_frames:
                    break
                    
        print("🛑 Silence detected. Processing...")
        return np.concatenate(audio_buffer).flatten()