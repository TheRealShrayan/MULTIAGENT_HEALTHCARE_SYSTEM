import os
import sys
import numpy as np

# 1. Register CUDA DLL paths for Windows before faster_whisper loads
if sys.platform == "win32":
    site_packages = os.path.join(sys.prefix, "Lib", "site-packages")
    nvidia_dirs = [
        os.path.join(site_packages, "nvidia", "cublas", "bin"),
        os.path.join(site_packages, "nvidia", "cudnn", "bin"),
    ]
    for d in nvidia_dirs:
        if os.path.exists(d):
            os.add_dll_directory(d)
            os.environ["PATH"] = d + os.path.pathsep + os.environ["PATH"]

from faster_whisper import WhisperModel

class STTEngine:
    def __init__(self):
        print("Loading Whisper 'medium.en' onto GPU (RTX 3050 Optimized)...")
        
        self.model = WhisperModel(
            "medium.en", 
            device="cuda", 
            compute_type="int8_float16" 
        )
        
        self.medical_prompt = (
            "The following is a clinical consultation and medical transcription discussing "
            "myocardial ischemia, angina, hypertension, arrhythmia, ECG, and blood pressure. "
            "Medications discussed include Lisinopril, Atorvastatin, and Metoprolol. "
            "The transcript focuses on accurate dosage, contraindications, and side effects."
        )

    def transcribe(self, audio_array, target_language="en"):
        """Transcribes audio numpy array to text with GPU acceleration and hallucination filters."""
        audio = audio_array.astype("float32")
        
        # Auto-normalize volume so quiet mic input won't be discarded by VAD
        max_amp = np.max(np.abs(audio))
        if max_amp > 0:
            audio = audio / max_amp
            
        segments, info = self.model.transcribe(
            audio,
            beam_size=5,
            language=target_language,
            initial_prompt=self.medical_prompt,
            condition_on_previous_text=False,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=500),
            temperature=[0.0, 0.2, 0.4, 0.6, 0.8],
            no_speech_threshold=0.6
        )
        
        transcript = " ".join([segment.text for segment in segments]).strip()
        return transcript