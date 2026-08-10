/**
 * API Client — wraps all fetch calls to the FastAPI backend.
 * Uses the Vite dev proxy (/api → localhost:8000), so no CORS issues.
 */

const API_BASE = '';  // empty = uses Vite proxy in dev

// ============================================================
// Helpers
// ============================================================

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Request failed');
  }
  return res.json();
}


// ============================================================
// Onboarding
// ============================================================

export async function onboard({ name, age, gender }) {
  return request('/api/onboard', {
    method: 'POST',
    body: JSON.stringify({ name, age: Number(age), gender }),
  });
}


// ============================================================
// Chat
// ============================================================

export async function sendMessage(sessionId, message) {
  return request('/api/chat', {
    method: 'POST',
    body: JSON.stringify({ session_id: sessionId, message }),
  });
}


// ============================================================
// Reports
// ============================================================

export async function generateReport(sessionId) {
  return request('/api/report/generate', {
    method: 'POST',
    body: JSON.stringify({ session_id: sessionId }),
  });
}

export async function getReport(sessionId) {
  return request(`/api/report/${sessionId}`);
}

export function getReportDownloadUrl(sessionId) {
  return `${API_BASE}/api/report/download/${sessionId}`;
}


// ============================================================
// Hospitals
// ============================================================

export async function findHospitals() {
  return request('/api/hospitals/find', { method: 'POST' });
}


// ============================================================
// Sessions
// ============================================================

export async function listSessions(userId) {
  return request(`/api/sessions/user/${userId}`);
}

export async function getSessionMessages(sessionId) {
  return request(`/api/sessions/${sessionId}/messages`);
}


// ============================================================
// Voice — STT
// ============================================================

export async function transcribeAudio(audioBlob) {
  const formData = new FormData();
  formData.append('audio', audioBlob, 'recording.webm');

  const res = await fetch(`${API_BASE}/api/stt`, {
    method: 'POST',
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'STT failed');
  }
  return res.json();
}


// ============================================================
// Voice — TTS (returns audio for playback)
// ============================================================

let currentAudio = null;

export async function speakText(text) {
  // Stop any currently playing audio first
  stopSpeaking();

  const res = await fetch(`${API_BASE}/api/tts`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
  });

  if (!res.ok) throw new Error('TTS failed');

  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  currentAudio = new Audio(url);
  currentAudio.play();

  currentAudio.onended = () => {
    URL.revokeObjectURL(url);
    currentAudio = null;
  };

  return currentAudio;
}

export function stopSpeaking() {
  if (currentAudio) {
    currentAudio.pause();
    currentAudio.currentTime = 0;
    currentAudio = null;
  }
}
