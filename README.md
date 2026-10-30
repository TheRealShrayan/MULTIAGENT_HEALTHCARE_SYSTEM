🏥 Lifelink AI — Multi-Agent Healthcare System
A modern, comprehensive healthcare assistant combining a LangGraph multi-agent backend, FastAPI server, local GPU-accelerated voice pipeline, MCP tool servers, and a premium React dashboard. The system processes patient queries, performs clinical retrievals using FAISS, detects medical emergencies, locates nearby hospitals with automatic Google Maps routing via Telegram, classifies ECG strip images using a custom MobileNetV2 CNN, generates PDF medical report cards, and secures every session with Google OAuth + JWT authentication. All session, patient, ECG, and report data is persisted in a Neon Cloud PostgreSQL serverless database. The system also includes an ambulance call-assistance workflow that can be started through the chat interface, including its request button, or by voice; the patient must explicitly confirm before the configured number is sent to Telegram and opened in the phone dialer through Android MacroDroid.
Project status: Local research and hackathon prototype. The application runs locally and uses selected external services through cloud APIs. It is not a production healthcare service, a clinically validated medical device, or an ambulance dispatch system.
---
🏗️ System Architecture
```mermaid
graph TD
    User([User]) <--> Frontend[React Dashboard]

    subgraph Auth [Authentication Layer]
        GoogleOAuth[Google OAuth 2.0]
        JWT[JWT Bearer Token]
    end

    subgraph Backend [FastAPI Server]
        Server[FastAPI Server]
        Graph[LangGraph Coordinator]
        NeonDB[(Neon Cloud PostgreSQL)]
        Report[Health Report Generator]
        ECGPred["ECG CNN Predictor&#10;MobileNetV2"]
        AuthSec[auth_security.py]
        %% ADDED: helper that sends the configured phone number to Telegram
        AmbulanceNotify["Ambulance Telegram Notifier&#10;backend/emergency/ambulance.py"]
    end

    subgraph Agents [LangGraph Multi-Agent Graph]
        Supervisor[Supervisor Agent]
        Heart[Heart Specialist]
        Medication[Medication Specialist]
        Emergency[Emergency Specialist]
        General[General Wellness Agent]
        %% ADDED: ambulance tool available to the Emergency Agent
        AmbulanceTool["request_ambulance()&#10;Emergency Agent Tool"]
    end

    subgraph RAG [Retrieval Augmented Generation]
        FAISS_H[FAISS Heart Index]
        FAISS_M[FAISS Medication Index]
        Tavily[Tavily Web Search]
    end

    subgraph Voice [Voice Engine]
        VAD[Silero VAD]
        STT[Faster-Whisper GPU]
        TTS[Edge-TTS Cloud]
    end

    subgraph MCP [MCP Tool Servers]
        MCP_H[Hospital Server]
        MCP_M[Medical Knowledge Server]
        MCP_R[Report Server]
    end

    subgraph Guards [Guardrails]
        InputVal[Input Validation]
    end

    %% ADDED: the request can originate from the chat button, chat text, or voice
    subgraph AmbulanceFlow [Ambulance Call Assistance]
        AmbulanceRequest["Ambulance request&#10;Button / Chat / Voice"]
        AmbulanceConfirm["Patient explicitly confirms&#10;CONFIRM AMBULANCE"]
        AmbulanceCancel["Patient can cancel&#10;CANCEL AMBULANCE"]
        MacroDroid["Android MacroDroid&#10;Extracts number from Telegram"]
        Dialer[Phone Dialer]
        ManualCall["Patient reviews number and manually taps Call"]
    end

    User --> GoogleOAuth
    GoogleOAuth --> JWT
    JWT --> AuthSec
    AuthSec --> Server

    Frontend <--> Server
    Server <--> Graph
    Graph <--> Supervisor
    Supervisor --> Heart & Medication & Emergency & General

    Heart --> FAISS_H
    Medication --> FAISS_M
    Heart & Medication & Emergency & General --> Tavily

    Server <--> NeonDB
    Report <--> NeonDB
    Report --> PDF[PDF Report Generator]

    ECGPred --> NeonDB
    Server --> ECGPred

    Frontend <--> Voice
    Server --> Telegram["Telegram Bot&#10;Location Triage + Ambulance Notifications"]

    MCP_H --> Heart & Emergency
    MCP_M --> Heart & Medication & General
    MCP_R --> Report

    Guards --> Server

    %% ADDED: ambulance request and confirmation use the existing chat/agent workflow
    Frontend --> AmbulanceRequest
    AmbulanceRequest --> Server
    Emergency --> AmbulanceConfirm
    AmbulanceConfirm --> AmbulanceTool
    AmbulanceTool --> AmbulanceNotify
    AmbulanceNotify --> Telegram
    AmbulanceRequest -.-> AmbulanceCancel
    AmbulanceCancel --> Server

    %% ADDED: Telegram notification triggers the phone-side MacroDroid workflow
    Telegram --> MacroDroid
    MacroDroid --> Dialer
    Dialer --> ManualCall

    %% Highlight only the newly added ambulance components
    classDef ambulanceAdded fill:#fff0f1,stroke:#c62828,stroke-width:2px,color:#7f1d1d;
    class AmbulanceNotify,AmbulanceTool,AmbulanceRequest,AmbulanceConfirm,AmbulanceCancel,MacroDroid,Dialer,ManualCall ambulanceAdded;
```
---
🌟 Key Features
Multi-Agent Orchestration: Powered by LangGraph, a supervisor dynamically routes queries to cardiology, pharmacology, emergency, or general wellness specialists. Each specialist has its own dedicated tool node.
ECG Image Analysis (CNN): Upload an ECG strip image and get rhythm classification from a trained MobileNetV2 model. Results (predicted class, confidence, class scores) are persisted in the database and can be used in follow-up conversations through patient context.
Google OAuth 2.0 + JWT Auth: Secure sign-in via Google. The backend verifies Google ID tokens server-side and issues application JWT bearer tokens. Protected routes enforce session ownership using `auth_security.py`.
Local RAG & Clinical Retrieval: Retrieval using local FAISS indexes for heart and medication knowledge, with Hugging Face `all-MiniLM-L6-v2` embeddings.
Interactive Voice Mode: Browser audio is uploaded to the FastAPI `/api/stt` endpoint and transcribed using Faster-Whisper GPU with a medical terminology prompt. Edge-TTS generates spoken responses. The terminal CLI also uses Silero VAD for microphone capture.
Emergency Hospital Finder: Integrated with Telegram. Requests GPS location from the user's phone, searches nearby hospitals via Google Places API (optional), OpenStreetMap Overpass, Nominatim, and a regional fallback list, and can open Google Maps directions.
Ambulance Call Assistance: Patients can initiate an ambulance request using the Request Ambulance button or naturally through chat or voice. The Emergency Agent asks for explicit confirmation. The patient must send exactly `CONFIRM AMBULANCE`; generic replies such as “yes” or “okay” do not authorize the request. The `request_ambulance` tool checks the conversation and the preceding confirmation prompt before calling `backend/emergency/ambulance.py`, which sends the configured `AMBULANCE_PHONE_NUMBER` through Telegram. Android MacroDroid extracts the number from the Telegram notification and opens the phone dialer. The patient must review the number and manually tap Call. The workflow does not automatically place a call or dispatch an ambulance. A pending request can be cancelled using the cancellation control or `CANCEL AMBULANCE`.
Comprehensive PDF Reports: Generates Markdown and styled PDF health reports from the patient's available session information. Reports are persisted and can be downloaded through the React UI.
MCP Tool Servers: Three dedicated FastMCP servers expose hospital finding, medical knowledge search, and report generation as reusable tools for MCP-compatible clients.
Neon Cloud PostgreSQL: Patient profiles, sessions, conversation messages, patient state, ECG analyses, and health reports are persisted in Neon Cloud PostgreSQL — no local PostgreSQL setup required.
Input Guardrails: A `guardrails/` module validates and sanitises user inputs before they reach the agent graph.
---
🗄️ Database Schema (Neon Cloud)
```text
users          — Patient profiles (id UUID, name, email, age, gender,
                 auth_provider, auth_subject, created_at)
sessions       — Conversation sessions (id UUID, user_id, title, created_at)
patient_state  — Live JSONB medical state per session
                 (symptoms, medications, allergies, vitals, chief_complaint…)
messages       — Full message history per session (speaker, agent_name, content)
health_reports — Generated report data + Markdown (JSONB + text)
ecg_analyses   — ECG CNN results per session (predicted_class, model_score,
                 class_scores JSONB, model_version, user_id, created_at)
```
Tables are initialized by the application's database initialization code. Check `backend/memory.py` for the current schema and initialization behaviour before making manual database changes.
> **Note:** Application records are persisted in NeonDB. The LangGraph workflow currently uses an in-memory checkpointer, so graph checkpoint state may not survive a backend restart. This is separate from the application-level session and message records stored in NeonDB.
---
🔌 API Routes
The ambulance request, confirmation, and cancellation messages use the existing authenticated `/api/chat` route. There is no separate ambulance API endpoint.
Tag	Endpoint	Description
Authentication	`/api/auth/google`	Google OAuth login → application JWT
Onboarding	`/api/onboard`	Legacy patient profile creation
Chat	`/api/chat`	Send messages to the LangGraph agent graph, including ambulance requests and confirmations
Sessions	`/api/sessions`	List and manage conversation sessions
Reports	`/api/report/generate`	Generate patient health report
Reports	`/api/report/{session_id}`	Retrieve report data
Reports	`/api/report/download/{session_id}`	Download report PDF
Hospitals	`/api/hospitals/find`	Trigger Telegram GPS hospital finder
Voice	`/api/stt`, `/api/tts`	Speech-to-text and text-to-speech
ECG Scanner	`/api/ecg/predict`	Upload ECG image → CNN prediction + database save
Health Check	`/api/health`	Liveness check
---
🔌 MCP Servers
Server	File	Tools Exposed
Hospital Server	`mcp_servers/hospital_server.py`	`find_nearby_hospitals`
Medical Knowledge Server	`mcp_servers/medical_server.py`	`search_heart_knowledge`, `search_medication_knowledge`, `search_medical_web`
Report Server	`mcp_servers/report_server.py`	`generate_health_report`
Each MCP server can be run independently and exposes its tools via the MCP protocol for external AI agents or IDE extensions.
---
🤖 Agent Tool Assignments
Agent	Tools Available
Heart Specialist	`search_heart_docs`, `web_search_medical`, `generate_health_report_card`, `find_nearest_hospitals`
Medication Specialist	`search_medication_docs`, `web_search_medical`, `generate_health_report_card`
Emergency Specialist	`web_search_medical`, `find_nearest_hospitals`, `request_ambulance`
General Wellness Agent	`web_search_medical`, `search_medication_docs`, `generate_health_report_card`, `find_nearest_hospitals`
The `request_ambulance` tool is assigned to the Emergency Agent. It requires the exact user message `CONFIRM AMBULANCE` and verifies that the preceding assistant message requested that confirmation before sending the Telegram notification.
---
🗂️ Project Structure
```text
HEALTHCARE_AGENT/
├── backend/
│   ├── server.py                 # FastAPI app entrypoint
│   ├── main.py                   # Terminal CLI entrypoint
│   ├── graph.py                  # LangGraph StateGraph + routers
│   ├── agents.py                 # Supervisor + specialist agents
│   ├── tools.py                  # FAISS retrievers + LangChain tools
│   ├── prompts.py                # System prompts for all agents
│   ├── memory.py                 # Neon DB class and CRUD operations
│   ├── report_generator.py       # Markdown + PDF report builder
│   ├── ecg_predictor.py          # MobileNetV2 ECG CNN inference
│   ├── auth_security.py          # JWT bearer dependency (FastAPI)
│   ├── token_manager.py          # Conversation trimming utility
│   ├── state_manager.py          # Patient state update helpers
│   ├── schemas.py                # Pydantic request/response models
│   ├── emergency/
│   │   └── ambulance.py          # Telegram ambulance-call notification helper
│   ├── models/ecg/               # ecg_model.keras + class_names.json
│   └── routes/
│       ├── auth.py               # Google OAuth → JWT
│       ├── onboarding.py         # Patient profile
│       ├── chat.py               # Agent graph invocation
│       ├── sessions.py           # Session management
│       ├── reports.py             # Report generation & download
│       ├── hospitals.py           # Hospital finder trigger
│       ├── voice.py               # STT / TTS endpoints
│       └── ecg.py                 # ECG image upload & prediction
├── frontend/
│   └── src/
│       ├── components/
│       │   ├── Onboarding.jsx    # Google sign-in page / feature list
│       │   ├── ChatInterface.jsx # Main chat UI + ambulance request controls
│       │   ├── ECGScanner.jsx    # ECG upload + results
│       │   ├── HospitalFinder.jsx
│       │   ├── ReportView.jsx
│       │   ├── Sidebar.jsx
│       │   └── VoiceButton.jsx
│       └── api.js                # API client
├── voice/                        # VAD · Faster-Whisper STT · Edge-TTS
├── mcp_servers/                  # FastMCP hospital / medical / report servers
├── guardrails/                   # Input validation & sanitisation
├── specialists/                  # Standalone specialist modules
├── ingestions/                   # FAISS index builders (heart + medication)
├── indexes/                      # Local FAISS vector stores
├── knowledges/                   # Source PDFs / medical texts
└── generated_reports/            # Output PDF reports
```
---
🚀 Getting Started
📋 Prerequisites
Python 3.11+
Node.js 18+
A Neon Cloud account with a PostgreSQL database
CUDA-compatible NVIDIA GPU (recommended for local Faster-Whisper STT)
A Google Cloud Console project with an OAuth 2.0 Web Client ID
A Telegram Bot token + chat ID (hospital finder and ambulance notification)
Android phone with MacroDroid configured for the ambulance dialer workflow
🔧 1. Backend Setup
Clone the repository and navigate to the project directory.
Create a `.env` file in the project root with the following keys:
```env
   # LLM (Groq)
   GROQ_API_KEY=your_groq_api_key

   # Web Search
   TAVILY_API_KEY=your_tavily_api_key

   # Neon Cloud PostgreSQL
   DB_HOST=your-project.c-5.eu-central-1.aws.neon.tech
   DB_PORT=5432
   DB_NAME=neondb
   DB_USER=neondb_owner
   DB_PASSWORD=your_neon_password

   # Authentication
   GOOGLE_CLIENT_ID=your_google_oauth_client_id
   JWT_SECRET_KEY=your_random_secret_min_32_chars

   # Telegram integrations
   TELEGRAM_BOT_TOKEN=your_telegram_bot_token
   TELEGRAM_CHAT_ID=your_telegram_chat_id
   GOOGLE_MAPS_API_KEY=your_google_maps_api_key  # Optional

   # Ambulance call assistance (use a test number for demonstrations)
   AMBULANCE_PHONE_NUMBER=+91XXXXXXXXXX
   ```
Keep `.env` out of Git. Never commit real API keys, database passwords, bot tokens, JWT secrets, or personal phone numbers.
Install dependencies using `uv` (recommended) or `pip`:
```bash
   uv sync
   # or
   pip install -e .
   ```
Perform ingestion of documents to compile the FAISS indexes, if they are not already present:
```bash
   uv run python -m ingestions.heart_ingestion
   uv run python -m ingestions.medication_ingestion
   ```
Place the trained ECG model artifacts in `backend/models/ecg/`:
```text
   backend/models/ecg/
   ├── ecg_model.keras
   ├── class_names.json
   └── preprocessing.json
   ```
Configure the Telegram bot and Android MacroDroid macro for the ambulance workflow. The macro should extract the `CALL_NUMBER` value from the notification and use the extracted variable in the dialer intent. Confirm that the configured number is a safe test number for demonstrations.
Run the FastAPI server:
```bash
   uv run python -m backend.server
   ```
💻 2. Frontend Setup
Open a new terminal and navigate to the frontend folder:
```bash
   cd frontend
   ```
Install Node modules and run the development server:
```bash
   npm install
   npm run dev
   ```
Open `http://localhost:5173` in your browser.
🔌 3. Running MCP Servers (Optional)
To expose tools via the MCP protocol for external AI agents or IDEs:
```bash
uv run python mcp_servers/hospital_server.py
uv run python mcp_servers/medical_server.py
uv run python mcp_servers/report_server.py
```
---
🎙️ Running CLI Interactive Mode
To test the system inside your terminal console with microphone/speaker access:
```bash
uv run python -m backend.main
```
---
🛣️ Roadmap / Next Steps
[ ] LangGraph Persistence Checkpointer — Replace `InMemorySaver` with a Neon-backed PostgreSQL checkpointer for cross-restart graph state persistence.
[ ] Streaming Responses — Wire up SSE/WebSocket streaming from LangGraph to the frontend.
[ ] Voice WebSocket — Replace HTTP audio-upload voice endpoints with a persistent WebSocket pipeline.
[ ] Deployability — Dockerize the backend + MCP servers for reproducible cloud deployment.
[ ] ECG Model Expansion — Train on a larger, more diverse ECG dataset for improved clinical coverage.
---
🛡️ Medical Disclaimer
This project is built for research and simulation purposes. Agent outputs — including ECG predictions — do not substitute for professional medical diagnosis, treatment, or prescriptions. The ECG model is an experimental hackathon classifier and is not a clinically validated diagnostic system. The ambulance feature is a call-assistance demonstration only; it does not dispatch an ambulance, automatically place a call, or verify emergency-service availability.