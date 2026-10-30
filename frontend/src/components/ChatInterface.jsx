import { useState, useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { sendMessage, speakText, stopSpeaking } from "../api";
import Header from "./Header";
import Sidebar from "./Sidebar";
import MessageBubble from "./MessageBubble";
import VoiceButton from "./VoiceButton";
import ReportView from "./ReportView";
import HospitalFinder from "./HospitalFinder";

export default function ChatInterface() {
  const navigate = useNavigate();
  const messagesEndRef = useRef(null);

  // Session state
  const [session, setSession] = useState(null);
  const [messages, setMessages] = useState([]);
  const [inputText, setInputText] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [voiceMode, setVoiceMode] = useState(false);

  // Modal state
  const [showReport, setShowReport] = useState(false);
  const [showHospital, setShowHospital] = useState(false);
  const [ambulanceConfirmationPending, setAmbulanceConfirmationPending] =
    useState(false);

  // Load session from storage
  useEffect(() => {
    const stored = sessionStorage.getItem("healthcare_session");
    if (!stored) {
      navigate("/");
      return;
    }
    const parsed = JSON.parse(stored);
    setSession(parsed);

    // Add welcome message
    setMessages([
      {
        speaker: "assistant",
        agent_name: "healthcare",
        message: `Hello ${parsed.name}! 👋 I am your **AI Healthcare Assistant**, powered by multiple specialized medical agents.\n\n⚠️ *Please note: I am an AI, not a doctor. Always consult a healthcare professional for medical decisions.*\n\nHow can I help you with your health today?`,
      },
    ]);
  }, [navigate]);

  // Auto-scroll to bottom
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  // Send message handler
  const handleSend = async (text) => {
    const msg = (text || inputText).trim();
    if (!msg || isLoading) return;

    // Add user message
    const userMsg = { speaker: "user", message: msg, agent_name: "user" };
    setMessages((prev) => [...prev, userMsg]);
    setInputText("");
    setIsLoading(true);

    // Stop any ongoing TTS
    stopSpeaking();

    try {
      const result = await sendMessage(session.session_id, msg);
      const aiMsg = {
        speaker: "assistant",
        message: result.response,
        agent_name: result.agent || "healthcare",
      };

      // Detect an explicit ambulance confirmation request.
      const responseText = String(result.response || "");

      const asksAmbulanceConfirmation =responseText.toUpperCase().includes("CONFIRM AMBULANCE");

      if (msg.toUpperCase() === "CONFIRM AMBULANCE") {
        setAmbulanceConfirmationPending(false);
      }
      if (msg.toUpperCase() === "CANCEL AMBULANCE") {
        setAmbulanceConfirmationPending(false);
      }

      if (asksAmbulanceConfirmation) {
        setAmbulanceConfirmationPending(true);
      }

      setMessages((prev) => [...prev, aiMsg]);
      // Execute the action selected by the AI supervisor.
      if (result.action === "open_ecg_scanner") {
        navigate("/ecg");
        return;
      }

      // If voice mode is on, speak the response
      if (voiceMode) {
        speakText(result.response).catch(() => {});
      }
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          speaker: "assistant",
          agent_name: "system",
          message: `❌ Error: ${err.message}. Please check that the backend is running.`,
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  // Handle voice transcription
  const handleVoiceTranscription = (text) => {
    if (text.trim()) {
      setInputText(text);
      // Auto-send in voice mode
      if (voiceMode) {
        handleSend(text);
      }
    }
  };

  // Handle keyboard
  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  // Session switch
  const handleSessionSwitch = (newSessionId) => {
    if (session) {
      const updated = { ...session, session_id: newSessionId };
      sessionStorage.setItem("healthcare_session", JSON.stringify(updated));
      setSession(updated);
      setMessages([]);
      setAmbulanceConfirmationPending(false)
    }
  };

  if (!session) return null;

  return (
    <div className="chat-layout">
      {/* Sidebar */}
      <Sidebar
        session={session}
        onNewChat={() => navigate("/")}
        onOpenReport={() => setShowReport(true)}
        onOpenHospital={() => setShowHospital(true)}
        onSessionSwitch={handleSessionSwitch}
      />

      {/* Main Content */}
      <div className="main-content">
        <Header
          session={session}
          voiceMode={voiceMode}
          onToggleVoice={() => {
            if (voiceMode) stopSpeaking();
            setVoiceMode(!voiceMode);
          }}
        />

        {/* Messages */}
        <div className="messages-area">
          {messages.length === 0 ? (
            <div className="messages-empty">
              <div className="messages-empty-icon">🩺</div>
              <div className="messages-empty-text">
                Good to see you, {session?.name?.split(" ")[0] || "there"}!
              </div>
              <div className="messages-empty-hint">
                Describe your symptoms or choose a quick action below
              </div>
              <div className="welcome-quick-actions">
                <button
                  className="welcome-quick-card"
                  onClick={() => navigate("/ecg")}
                >
                  <span className="welcome-quick-icon">🫀</span>
                  <span className="welcome-quick-label">ECG Scanner</span>
                  <span className="welcome-quick-sub">
                    Upload &amp; analyse an ECG image
                  </span>
                </button>
                <button
                  className="welcome-quick-card"
                  onClick={() => setShowHospital(true)}
                >
                  <span className="welcome-quick-icon">🏥</span>
                  <span className="welcome-quick-label">Find Hospitals</span>
                  <span className="welcome-quick-sub">
                    Locate nearby emergency care
                  </span>
                </button>
                <button
                  className="welcome-quick-card"
                  onClick={() => setShowReport(true)}
                >
                  <span className="welcome-quick-icon">📋</span>
                  <span className="welcome-quick-label">Health Report</span>
                  <span className="welcome-quick-sub">
                    Generate your consultation PDF
                  </span>
                </button>
              </div>
            </div>
          ) : (
            messages.map((msg, i) => (
              <MessageBubble key={i} message={msg} session={session} />
            ))
          )}

          {/* Typing indicator */}
          {isLoading && (
            <div className="typing-indicator">
              <div
                className="message-avatar"
                style={{
                  background: "rgba(14, 165, 233, 0.15)",
                  border: "1px solid rgba(14, 165, 233, 0.2)",
                  width: 36,
                  height: 36,
                  borderRadius: "50%",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontSize: 16,
                }}
              >
                🤖
              </div>
              <div className="typing-dots">
                <div className="typing-dot" />
                <div className="typing-dot" />
                <div className="typing-dot" />
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Ambulance Confirmation Actions */}
        {ambulanceConfirmationPending && (
          <div
            style={{
              display: "flex",
              justifyContent: "center",
              alignItems: "center",
              gap: "12px",
              padding: "12px",
              flexWrap: "wrap",
            }}
          >
            <button
              type="button"
              onClick={() => handleSend("CONFIRM AMBULANCE")}
              disabled={isLoading}
              style={{
                background: "#dc2626",
                color: "#fff",
                border: "none",
                borderRadius: "10px",
                padding: "12px 18px",
                fontWeight: 600,
                cursor: "pointer",
              }}
            >
              🚑 Confirm & Open Dialer
            </button>

            <button
              type="button"
              onClick={() => handleSend("CANCEL AMBULANCE")}
              disabled={isLoading}
              style={{
                background: "#64748b",
                color: "#fff",
                border: "none",
                borderRadius: "10px",
                padding: "12px 18px",
                fontWeight: 600,
                cursor: "pointer",
              }}
            >
              Cancel Request
            </button>
          </div>
        )}

        {/* Input Bar */}
        <div className="input-bar">
          <button
            type="button"
            onClick={() => handleSend("I need an ambulance")}
            disabled={isLoading || ambulanceConfirmationPending}
            style={{
              background: "#dc2626",
              color: "#ffffff",
              border: "none",
              borderRadius: "10px",
              padding: "10px 14px",
              fontWeight: 600,
              cursor: "pointer",
              whiteSpace: "nowrap",
              opacity: isLoading || ambulanceConfirmationPending ? 0.6 : 1,
            }}
          >
            🚑 Request Ambulance
          </button>

          <VoiceButton
            onTranscription={handleVoiceTranscription}
            disabled={isLoading}
          />

          <div className="input-wrapper">
            <input
              type="text"
              className="chat-input"
              placeholder={
                voiceMode
                  ? "🎙️ Voice mode active — click mic or type"
                  : "Describe your symptoms..."
              }
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={isLoading}
            />
          </div>

          <button
            className="btn-icon send"
            onClick={() => handleSend()}
            disabled={!inputText.trim() || isLoading}
            title="Send message"
          >
            ➤
          </button>
        </div>
      </div>

      {/* Modals */}
      {showReport && (
        <ReportView
          sessionId={session.session_id}
          onClose={() => setShowReport(false)}
        />
      )}
      {showHospital && (
        <HospitalFinder onClose={() => setShowHospital(false)} />
      )}
    </div>
  );
}
