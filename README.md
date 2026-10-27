# 🏥 Lifelink AI — Multi-Agent Healthcare System

A modern, comprehensive healthcare assistant combining a LangGraph multi-agent backend, FastAPI server, local GPU-accelerated voice pipeline, MCP tool servers, and a premium React dashboard. The system processes patient queries, performs clinical retrievals using FAISS, detects medical emergencies, locates nearby hospitals with automatic Google Maps routing via Telegram, classifies ECG strip images using a custom MobileNetV2 CNN, generates PDF medical report cards, and secures every session with Google OAuth + JWT authentication. All session, patient, ECG, and report data is persisted in a **Neon Cloud PostgreSQL** serverless database.

---

## 🏗️ System Architecture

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
    end

    subgraph Agents [LangGraph Multi-Agent Graph]
        Supervisor[Supervisor Agent]
        Heart[Heart Specialist]
        Medication[Medication Specialist]
        Emergency[Emergency Specialist]
        General[General Wellness Agent]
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
    Server --> Telegram["Telegram Bot&#10;Location Triage"]

    MCP_H --> Heart & Emergency
    MCP_M --> Heart & Medication & General
    MCP_R --> Report

    Guards --> Server
```

---

## 🌟 Key Features

1. **Multi-Agent Orchestration**: Powered by LangGraph, a supervisor dynamically routes queries to cardiology, pharmacology, emergency, or general wellness specialists. Each specialist has its own dedicated tool node.
2. **ECG Image Analysis (CNN)**: Upload an ECG strip image and get instant rhythm classification from a trained MobileNetV2 model. Results (predicted class, confidence, class scores) are persisted in the database and automatically injected into every agent's patient context header for informed follow-up conversations.
3. **Google OAuth 2.0 + JWT Auth**: Secure sign-in via Google. The backend verifies Google ID tokens server-side and issues short-lived (8-hour) HS256 JWT bearer tokens. All protected routes enforce session ownership using `auth_security.py`.
4. **Local RAG & Clinical Retrieval**: High-fidelity retrieval using local FAISS indexes pre-loaded with medical guidelines and literature (HuggingFace `all-MiniLM-L6-v2` embeddings).
5. **Interactive Voice Mode**: Zero-delay continuous voice interactions featuring Silero Voice Activity Detection (VAD), Faster-Whisper GPU transcription, and Edge-TTS synthesis.
6. **Emergency Hospital Finder**: Integrated with Telegram. Triggers a GPS-request button on the user's phone, searches nearest hospitals via Google Places API → OpenStreetMap Overpass → Nominatim → offline cache (multi-source fallback), and automatically opens Google Maps directions.
7. **Comprehensive PDF Reports**: Automatic Markdown and styled PDF generation checking for drug-allergy contraindications, gender-specific risk factors, and ECG findings. Reports are persisted and downloadable via the React UI.
8. **MCP Tool Servers**: Three dedicated FastMCP servers exposing hospital finding, medical knowledge search, and report generation as reusable tool endpoints for external AI agents or IDE extensions.
9. **Neon Cloud PostgreSQL**: All patient profiles, sessions, conversation messages, patient state, ECG analyses, and health reports are persisted in a serverless Neon Cloud database — no local PostgreSQL setup required.
10. **Input Guardrails**: A `guardrails/` module validates and sanitises user inputs before they reach the agent graph.

---

## 🗄️ Database Schema (Neon Cloud)

```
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

Tables are **auto-created** on first run via `init_db()` — no manual migration needed.

> **Note:** The `users` table was extended to support Google OAuth fields (`email`, `auth_provider`, `auth_subject`). Existing rows are unaffected — the new columns are nullable with a partial unique index on `(auth_provider, auth_subject)`.

---

## 🔌 API Routes

| Tag | Prefix | Description |
|---|---|---|
| **Authentication** | `/api/auth/google` | Google OAuth login → JWT token |
| **Onboarding** | `/api/onboarding` | Patient profile creation |
| **Chat** | `/api/chat` | Send messages to the LangGraph agent graph |
| **Sessions** | `/api/sessions` | List and manage conversation sessions |
| **Reports** | `/api/reports` | Generate and retrieve PDF health reports |
| **Hospitals** | `/api/hospitals` | Trigger Telegram GPS hospital finder |
| **Voice** | `/api/stt`, `/api/tts` | Speech-to-text and text-to-speech |
| **ECG Scanner** | `/api/ecg/predict` | Upload ECG image → CNN prediction + DB save |
| **Health Check** | `/api/health` | Liveness check |

---

## 🔌 MCP Servers

| Server | File | Tools Exposed |
|---|---|---|
| **Hospital Server** | `mcp_servers/hospital_server.py` | `find_nearby_hospitals` |
| **Medical Knowledge Server** | `mcp_servers/medical_server.py` | `search_heart_knowledge`, `search_medication_knowledge`, `search_medical_web` |
| **Report Server** | `mcp_servers/report_server.py` | `generate_health_report` |

Each MCP server can be run independently and exposes its tools via the MCP protocol for external AI agents or IDE extensions.

---

## 🤖 Agent Tool Assignments

| Agent | Tools Available |
|---|---|
| **Heart Specialist** | `search_heart_docs`, `web_search_medical`, `generate_health_report_card`, `find_nearest_hospitals` |
| **Medication Specialist** | `search_medication_docs`, `web_search_medical`, `generate_health_report_card` |
| **Emergency Specialist** | `web_search_medical`, `find_nearest_hospitals` |
| **General Wellness Agent** | `web_search_medical`, `search_medication_docs`, `generate_health_report_card`, `find_nearest_hospitals` |

All agents automatically receive the patient's latest ECG analysis in their system prompt context header (injected by `_get_patient_context_header()` in `agents.py`).

---

## 🗂️ Project Structure

```
HEALTHCARE_AGENT/
├── backend/
│   ├── server.py             # FastAPI app entrypoint
│   ├── graph.py              # LangGraph StateGraph + routers
│   ├── agents.py             # Supervisor + 4 specialist agents
│   ├── tools.py              # FAISS retrievers + all LangChain tools
│   ├── prompts.py            # System prompts for all agents
│   ├── memory.py             # Neon DB class (all CRUD + auto-init)
│   ├── report_generator.py   # Markdown + PDF report builder
│   ├── ecg_predictor.py      # MobileNetV2 ECG CNN inference
│   ├── auth_security.py      # JWT bearer dependency (FastAPI)
│   ├── token_manager.py      # Conversation trimming utility
│   ├── state_manager.py      # Patient state update helpers
│   ├── schemas.py            # Pydantic request/response models
│   ├── models/ecg/           # ecg_model.keras + class_names.json
│   └── routes/
│       ├── auth.py           # Google OAuth → JWT
│       ├── onboarding.py     # Patient profile
│       ├── chat.py           # Agent graph invocation
│       ├── sessions.py       # Session management
│       ├── reports.py        # Report generation & download
│       ├── hospitals.py      # Hospital finder trigger
│       ├── voice.py          # STT / TTS endpoints
│       └── ecg.py            # ECG image upload & prediction
├── frontend/
│   └── src/
│       ├── components/
│       │   ├── Onboarding.jsx    # Google sign-in page
│       │   ├── ChatInterface.jsx # Main chat UI
│       │   ├── ECGScanner.jsx    # Drag-and-drop ECG upload + results
│       │   ├── HospitalFinder.jsx
│       │   ├── ReportView.jsx
│       │   ├── Sidebar.jsx
│       │   └── VoiceButton.jsx
│       └── api.js            # Axios client (all API calls)
├── voice/                    # VAD · Faster-Whisper STT · Edge-TTS
├── mcp_servers/              # FastMCP hospital / medical / report servers
├── guardrails/               # Input validation & sanitisation
├── specialists/              # Standalone specialist modules
├── ingestions/               # FAISS index builders (heart + medication)
├── indexes/                  # Local FAISS vector stores
├── knowledges/               # Source PDFs / medical texts
└── generated_reports/        # Output PDF reports
```

---

## 🚀 Getting Started

### 📋 Prerequisites
- **Python 3.11+**
- **Node.js 18+**
- A **Neon Cloud** account with a PostgreSQL database (tables are auto-created on first run)
- **CUDA-compatible GPU** (highly recommended for Whisper STT)
- A **Google Cloud Console** project with an OAuth 2.0 Web Client ID (for Google Sign-In)
- A **Telegram Bot** token + chat ID (for the emergency hospital finder)

### 🔧 1. Backend Setup
1. Clone the repository and navigate to the project directory.
2. Create a `.env` file in the root with the following keys:
   ```env
   # LLM (Groq)
   GROQ_API_KEY=your_groq_api_key

   # Web Search
   TAVILY_API_KEY=your_tavily_api_key

   # Neon Cloud PostgreSQL (serverless — no local DB needed)
   DB_HOST=your-project.c-5.eu-central-1.aws.neon.tech
   DB_PORT=5432
   DB_NAME=neondb
   DB_USER=neondb_owner
   DB_PASSWORD=your_neon_password

   # Authentication
   GOOGLE_CLIENT_ID=your_google_oauth_client_id   # Google Cloud Console
   JWT_SECRET_KEY=a-random-secret-min-32-chars      # openssl rand -hex 32

   # Emergency Hospital Finder
   TELEGRAM_BOT_TOKEN=your_telegram_bot_token
   TELEGRAM_CHAT_ID=your_telegram_chat_id
   GOOGLE_MAPS_API_KEY=your_google_maps_api_key    # Optional — improves hospital accuracy

   # Optional: Voice / STT APIs
   DEEPGRAM_API_KEY=your_deepgram_key
   CARTESIA_API_KEY=your_cartesia_key
   ```
3. Install dependencies using `uv` (recommended) or `pip`:
   ```bash
   uv sync
   # or
   pip install -e .
   ```
4. Perform ingestion of documents to compile the FAISS indexes:
   ```bash
   uv run python -m ingestions.heart_ingestion
   uv run python -m ingestions.medication_ingestion
   ```
5. Place the trained ECG model artifacts in `backend/models/ecg/`:
   ```
   backend/models/ecg/
   ├── ecg_model.keras
   ├── class_names.json
   └── preprocessing.json
   ```
6. Run the FastAPI server:
   ```bash
   uv run python -m backend.server
   ```

### 💻 2. Frontend Setup
1. Open a new terminal and navigate to the frontend folder:
   ```bash
   cd frontend
   ```
2. Install node modules and run the development server:
   ```bash
   npm install
   npm run dev
   ```
3. Open [http://localhost:5173](http://localhost:5173) in your browser.

### 🔌 3. Running MCP Servers (Optional)
To expose tools via the MCP protocol for external AI agents or IDEs:
```bash
uv run python mcp_servers/hospital_server.py
uv run python mcp_servers/medical_server.py
uv run python mcp_servers/report_server.py
```

---

## 🎙️ Running CLI Interactive Mode
To test the system inside your terminal console with full microphone/speaker access:
```bash
uv run python -m backend.main
```

---

## 🛣️ Roadmap / Next Steps

- [ ] **LangGraph Persistence Checkpointer** — Replace `InMemorySaver` with a Neon-backed PostgreSQL checkpointer for true cross-session graph state persistence
- [ ] **Streaming Responses** — Wire up SSE/WebSocket streaming from LangGraph to the frontend
- [ ] **Voice WebSocket** — Replace HTTP polling voice endpoint with a persistent WebSocket pipeline
- [ ] **Deployability** — Dockerize the backend + MCP servers for one-command cloud deployment
- [ ] **ECG Model Expansion** — Train on a larger, more diverse ECG dataset for improved clinical coverage

---

## 🛡️ Medical Disclaimer
*This project is built for research and simulation purposes. The agent outputs — including ECG predictions — do not substitute for professional medical diagnostics, treatments, or prescriptions. The ECG model is an experimental hackathon classifier and is **not** a clinically validated diagnostic system.*
