# voice/vad.py
import queue
import numpy as np
import sounddevice as sd
import torch
from voice.config import SAMPLE_RATE, CHUNK_SIZE, VAD_THRESHOLD, SILENCE_DURATION

class SileroVADContinuous:
    def __init__(self, stt_callback):
        self.stt_callback = stt_callback
        # Load Silero VAD (optimized for CPU/GPU)
        self.model, utils = torch.hub.load(repo_or_dir='snakers4/silero-vad', model='silero_vad')
        self.get_speech_timestamps = utils[0]
        
        self.audio_queue = queue.Queue()
        self.is_listening = False
        
    def _audio_callback(self, indata, frames, time, status):
        """Pushes raw mic audio to the processing queue."""
        if self.is_listening:
            self.audio_queue.put(indata.copy())

    def start_listening(self):
        self.is_listening = True
        stream = sd.InputStream(
            samplerate=SAMPLE_RATE, 
            channels=1, 
            dtype='float32', 
            callback=self._audio_callback
        )
        
        audio_buffer = []
        silence_frames = 0
        max_silence_frames = int((SAMPLE_RATE / CHUNK_SIZE) * SILENCE_DURATION)
        is_speaking = False

        print("\n🎙️ Listening...")
        with stream:
            while self.is_listening:
                chunk = self.audio_queue.get()
                audio_buffer.append(chunk)
                
                # Convert chunk to tensor for VAD
                tensor_chunk = torch.from_numpy(chunk.squeeze())
                speech_prob = self.model(tensor_chunk, SAMPLE_RATE).item()
                
                if speech_prob > VAD_THRESHOLD:
                    is_speaking = True
                    silence_frames = 0
                elif is_speaking:
                    silence_frames += 1
                    
                # Endpoint detected!
                if is_speaking and silence_frames > max_silence_frames:
                    is_speaking = False
                    silence_frames = 0
                    
                    # Flatten buffer and trigger STT
                    complete_audio = np.concatenate(audio_buffer).flatten()
                    audio_buffer = [] # Reset buffer for next utterance
                    
                    self.stt_callback(complete_audio)

    def stop(self):
        self.is_listening = False