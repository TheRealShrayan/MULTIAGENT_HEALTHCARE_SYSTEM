# 🏥 AI Multi-Agent Healthcare System

A modern, comprehensive healthcare assistant combining a LangGraph multi-agent backend, FastAPI server, local GPU-accelerated voice pipeline, and a premium React dashboard. The system processes patient queries, performs clinical retrievals using FAISS, detects medical emergencies, locates nearby hospitals with automatic Google Maps routing via a Telegram integration, and generates PDF medical report cards.

---

## 🏗️ System Architecture

```mermaid
graph TD
    User([User]) <--> Frontend[React Dashboard / CLI]
    
    subgraph Backend [FastAPI Server / CLI Engine]
        Server[FastAPI Server]
        Graph[LangGraph Coordinator]
        DB[(PostgreSQL Database)]
        Report[Health Report Generator]
    end
    
    subgraph Specialists [LangGraph Agents]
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

    Frontend <--> Server
    Server <--> Graph
    Graph <--> Supervisor
    Supervisor --> Heart & Medication & Emergency & General
    Heart --> FAISS_H
    Medication --> FAISS_M
    Heart & Medication & Emergency & General --> Tavily
    
    Server <--> DB
    Report <--> DB
    Report --> PDF[PDF Report Generator]
    
    Frontend <--> Voice
    Server --> Telegram[Telegram Bot Location Triage]
```

---

## 🌟 Key Features

1. **Multi-Agent Orchestration**: Powered by LangGraph, a supervisor dynamically routes queries to cardiology, pharmacology, emergency, or general wellness specialists.
2. **Local RAG & Clinical Retrieval**: High-fidelity retrieval using local FAISS indexes pre-loaded with medical guidelines and literature.
3. **Interactive Voice Mode**: Zero-delay continuous voice interactions featuring Silero Voice Activity Detection (VAD), Faster-Whisper GPU transcription, and Edge-TTS synthesis.
4. **Emergency Hospital Finder**: Integrated with Telegram. Triggers a GPS-request button on the user's phone, searches nearest hospitals via OpenStreetMap Overpass API, and automatically opens Google Maps directions.
5. **Comprehensive PDF Prescriptions**: Automatic Markdown and styled PDF generation checking for drug-allergy contraindications and gender-specific risk factors.

---

## 🚀 Getting Started

### 📋 Prerequisites
- **Python 3.11+**
- **Node.js 18+**
- **PostgreSQL** running locally
- **CUDA-compatible GPU** (highly recommended for Whisper STT)

### 🔧 1. Backend Setup
1. Clone the repository and navigate to the project directory.
2. Create a `.env` file in the root with the following keys:
   ```env
   GROQ_API_KEY=your_groq_api_key
   TAVILY_API_KEY=your_tavily_api_key
   DB_HOST=localhost
   DB_PORT=5432
   DB_NAME=healthcare_agent
   DB_USER=postgres
   DB_PASSWORD=your_postgres_password
   TELEGRAM_BOT_TOKEN=your_telegram_bot_token
   TELEGRAM_CHAT_ID=your_telegram_chat_id
   ```
3. Install dependencies using your preferred package manager (e.g., `uv` or `pip`):
   ```bash
   pip install -r pyproject.toml
   ```
4. Perform ingestion of documents to compile the FAISS indexes:
   ```bash
   uv run python -m ingestions.heart_ingestion
   uv run python -m ingestions.medication_ingestion
   ```
5. Run the server:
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

---

## 🎙️ Running CLI Interactive Mode
To test the system inside your terminal console with full microphone/speaker access:
```bash
uv run python -m backend.main
```

---

## 🛡️ Medical Disclaimer
*This project is built for research and simulation purposes. The agent outputs do not substitute for professional medical diagnostics, treatments, or prescriptions.*
