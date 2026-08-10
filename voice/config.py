# voice/config.py

# Audio Settings
SAMPLE_RATE = 16000
CHUNK_SIZE = 512

# VAD Settings
VAD_THRESHOLD = 0.5         # Higher = stricter speech detection
SILENCE_DURATION = 0.8      # Seconds of silence before sending to STT

# Whisper Settings
STT_MODEL = "small.en"
STT_DEVICE = "cuda"         # Forces GTX 1650 usage
STT_COMPUTE = "int8"        # Essential for 4GB VRAM
# This prompt forces Whisper to expect medical terminology, massively boosting accuracy.
MEDICAL_PROMPT = (
    "Medical consultation transcript. Symptoms, diseases, and medications: "
    "hypertension, dyspnea, tachycardia, electrocardiogram, ibuprofen, acetaminophen, auscultation."
)