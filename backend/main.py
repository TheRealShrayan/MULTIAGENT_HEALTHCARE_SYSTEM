import sys
import os
import subprocess
import re

from dotenv import load_dotenv

# --- NEW VOICE IMPORTS ---
from voice.microphone import VADMicrophone
from voice.stt import STTEngine
from voice.tts import StreamingTTS

# Auto-redirect to .venv Python interpreter if running with global Python
venv_python = os.path.abspath(os.path.join(os.path.dirname(__file__), ".venv", "Scripts", "python.exe"))
if os.path.exists(venv_python) and sys.executable.lower() != venv_python.lower():
    sys.exit(subprocess.call([venv_python] + sys.argv))

# Ensure UTF-8 output encoding for Windows terminal compatibility
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_groq import ChatGroq
from langchain_ollama import ChatOllama

from backend.memory import Database
from backend.graph import create_workflow
from backend.report_generator import HealthReportGenerator

load_dotenv()

# Initialize the new Voice Engine 
mic = VADMicrophone()
stt = STTEngine()
tts = StreamingTTS()

def print_banner():
    print("=" * 70)
    print("🏥  AI MULTI-AGENT HEALTHCARE SYSTEM (TERMINAL CLI)")
    print("=" * 70)

def setup_patient_profile(db: Database):
    print("\n--- PATIENT PROFILE ONBOARDING ---")
    use_default = input("Use default profile (Shrayan, Age: 21, Male)? (y/n): ").strip().lower()

    if use_default in ["y", "yes", ""]:
        name = "Shrayan"
        age = 21
        gender = "Male"
    else:
        name = input("Enter Patient Name: ").strip() or "Patient"
        age_str = input("Enter Patient Age: ").strip()
        try:
            age = int(age_str)
        except ValueError:
            age = 30
        gender_raw = input("Enter Gender (Male/Female/Other): ").strip().capitalize()
        gender = gender_raw if gender_raw in ["Male", "Female", "Other"] else "Male"

    voice_mode = input("Enable Voice Talking Mode (Speak responses aloud)? (y/n): ").strip().lower() in ["y", "yes"]

    user_id = db.get_or_create_user(name=name, age=age, gender=gender)
    session_id = db.create_session(user_id=user_id, title="Terminal Conversation")

    return name, age, gender, session_id, voice_mode

def listen_from_microphone():
    """Uses Smart VAD to record until you stop speaking, then uses GPU STT."""
    audio_array = mic.listen()
    print("⏳ Transcribing...")
    text = stt.transcribe(audio_array)
    return text.strip()

def stream_text_to_tts(text):
    """Passes text to the background queued TTS worker to eliminate pauses."""
    tts.speak(text)

def run_cli():
    print_banner()

    print("\nSelect LLM Provider (Asked once at system launch):")
    print("  1. Local Ollama (phi4-mini:latest / llama3) [No Rate Limits! 🚀]")
    print("  2. Groq Cloud (llama-3.3-70b-versatile) [Default ⚡]")
    provider_choice = input("Choice (1/2, default 2): ").strip()

    if provider_choice == "1":
        ollama_model = os.getenv("OLLAMA_MODEL", "phi4-mini:latest")
        provider_name = f"Local Ollama ({ollama_model})"
        llm = ChatOllama(
            model=ollama_model,
            temperature=0.0,
        )
    else:
        provider_name = "Groq Cloud (llama-3.3-70b-versatile)"
        llm = ChatGroq(
            model="llama-3.3-70b-versatile",
            temperature=0.0,
            max_retries=3,
        )

    db = Database()
    name, age, gender, session_id, voice_mode = setup_patient_profile(db)

    print("\n" + "-" * 70)
    print(f"👤 Patient: {name} | Age: {age} | Gender: {gender}")
    print(f"🆔 Session ID: {session_id}")
    print(f"🔊 Voice Talking Mode: {'ENABLED 🗣️' if voice_mode else 'DISABLED 🔇'}")
    print(f"⚡ LLM Provider: {provider_name}")
    print("-" * 70)
    
    workflow = create_workflow(llm=llm)

    greeting = f"Hello {name}! I am your AI Healthcare Assistant. Please note I am an AI, not a doctor. How can I help you with your health today?"
    print(f"\n🤖 [Healthcare Assistant] > {greeting}\n")

    if voice_mode:
        stream_text_to_tts(greeting)

    while True:
        try:
            if voice_mode:
                prompt_label = f"👤 [{name}] (Type or press ENTER to speak) > "
            else:
                prompt_label = f"👤 [{name}] > "

            user_input = input(prompt_label).strip()
        except (KeyboardInterrupt, EOFError):
            print("\nExiting session. Take care!")
            break

        # Check for dynamic Voice Mode toggling
        if user_input.lower() in ["voice on", "v on", "voice off", "v off"]:
            voice_mode = user_input.lower() in ["voice on", "v on"]
            status_str = "ENABLED 🗣️" if voice_mode else "DISABLED 🔇"
            print(f"\n🔊 Voice Talking Mode is now {status_str}!\n")
            if voice_mode:
                stream_text_to_tts("Voice Talking Mode enabled.")
            continue

        # Trigger Smart VAD Microphone
        if voice_mode and (not user_input or user_input.lower() in ["mic", "listen"]):
            spoken_text = listen_from_microphone()
            if spoken_text:
                print(f"🗣️ [Voice Transcribed] > {spoken_text}")
                user_input = spoken_text
            else:
                continue

        if not user_input:
            continue

        if user_input.lower() in ["exit", "quit", "q"]:
            print("\nGoodbye! Session saved to database.")
            break

        # Report Generator
        if any(kw in user_input.lower() for kw in ["generate report", "report card"]):
            print("\n" + "=" * 70)
            print("📊 GENERATING PATIENT HEALTH REPORT CARD & PDF...")
            print("=" * 70)
            try:

                # Import the generator (ensure this is at the top of main.py: from report_generator import HealthReportGenerator)
                generator = HealthReportGenerator()
                report_res = generator.generate_report(session_id)
                
                markdown_report = report_res.get("report_markdown", "No report content generated.")
                pdf_path = report_res.get("pdf_path")

                # 1. Show the Markdown output in the terminal
                print("\n" + markdown_report + "\n")
                print("=" * 70)
                
                # 2. Show the clickable local PDF path
                if pdf_path:
                    print(f"📄 PDF PRESCRIPTION REPORT SAVED LOCALLY AT:\n👉 {pdf_path}")
                else:
                    print("⚠️ PDF export encountered an issue, but Markdown report was generated.")
                print("=" * 70 + "\n")

            except Exception as e:
                print(f"⚠️ Error generating report card: {e}\n")

            continue

        # Hospital Finder
        if any(kw in user_input.lower() for kw in ["hospital", "hospitals"]):
            print("\n" + "=" * 70)
            print("🏥 FINDING TOP 3 NEAREST EMERGENCY HOSPITALS...")
            try:
                from backend.tools import find_nearest_hospitals
                hospitals_out = find_nearest_hospitals.invoke({"location": "me"})
                print(f"\n{hospitals_out}\n")
                if voice_mode:
                    stream_text_to_tts("I have found the closest emergency hospitals and loaded live driving directions.")
            except Exception as e:
                print(f"[Error] Could not find hospitals: {e}\n")
            continue

        # Execute Graph
        print("⏳ Processing query through specialist agents...")
        try:
            inputs = {
                "messages": [HumanMessage(content=user_input)],
                "session_id": session_id,
            }
            config = {"configurable": {"thread_id": session_id}}

            result = workflow.invoke(inputs,config=config)
            messages = result.get("messages", [])
            new_responses = [m for m in messages if isinstance(m, AIMessage) and getattr(m, "content", None)]

            if new_responses:
                latest_response = new_responses[-1] 
                content = str(latest_response.content).strip()
                if content:
                    print(f"\n🤖 [Healthcare Agent] > {content}\n")
                    if voice_mode:
                        # MAGIC HAPPENS HERE: TTS streams sentence by sentence
                        stream_text_to_tts(content)
            else:
                resp_text = "Thank you for the information. Is there anything else you'd like to share?"
                print(f"\n🤖 [Healthcare Agent] > {resp_text}\n")
                if voice_mode:
                    stream_text_to_tts(resp_text)

        except Exception as e:
            print(f"\n[Error] Could not process request: {e}\n")

if __name__ == "__main__":
    run_cli()