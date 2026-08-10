# voice/pipeline.py
import threading
from voice.vad import SileroVADContinuous
from voice.stt import STTEngine
from voice.tts import StreamingTTS

class VoicePipeline:
    def __init__(self, llm_stream_function):
        """
        llm_stream_function: A function that takes a string (user prompt) 
        and returns a generator yielding string tokens.
        """
        self.stt = STTEngine()
        self.tts = StreamingTTS()
        self.llm_stream = llm_stream_function
        self.vad = SileroVADContinuous(self.handle_speech)
        
    def start(self):
        # Run VAD in a separate thread so it doesn't block
        threading.Thread(target=self.vad.start_listening, daemon=True).start()

    def handle_speech(self, audio_array):
        """Triggered automatically by VAD when the user stops speaking."""
        # 1. User started speaking, interrupt any ongoing AI speech (Barge-in)
        self.tts.stop_playback() 
        
        # 2. Transcribe
        print("Transcribing...")
        text = self.stt.transcribe(audio_array)
        if not text:
            return
            
        print(f"User: {text}")
        
        # 3. Get LLM Stream & Route to TTS
        # Reset TTS interruption flag
        self.tts.is_interrupted = False 
        token_generator = self.llm_stream(text)
        self._stream_to_tts(token_generator)

    def _stream_to_tts(self, token_generator):
        """Buffers tokens into sentences, sending them to TTS immediately."""
        sentence_buffer = ""
        # Punctuation marks that signal a complete thought to synthesize
        delimiters = ['.', '?', '!', '\n'] 
        
        print("AI: ", end="", flush=True)
        for token in token_generator:
            if self.tts.is_interrupted:
                break
                
            print(token, end="", flush=True)
            sentence_buffer += token
            
            # If we hit a natural pause, synthesize what we have so far
            if any(d in sentence_buffer for d in delimiters):
                self.tts.play_sentence(sentence_buffer.strip())
                sentence_buffer = "" # Clear buffer for next sentence
                
        # Play any remaining text that didn't end in punctuation
        if sentence_buffer.strip() and not self.tts.is_interrupted:
            self.tts.play_sentence(sentence_buffer.strip())
        print("\n")