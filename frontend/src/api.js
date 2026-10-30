/**
 * Lifelink AI API Client
 * Adds authentication to API requests and supports session recovery.
 */

const API_BASE = '';

const TOKEN_KEY = 'lifelink_access_token';
const USER_KEY = 'lifelink_user';

// ============================================================
// Authentication helpers
// ============================================================

function authHeaders(extraHeaders = {}) {
  const headers = new Headers(extraHeaders);
  const token = sessionStorage.getItem(TOKEN_KEY);

  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  return headers;
}

export function getAuthenticatedUser() {
  const value = sessionStorage.getItem(USER_KEY);

  if (!value) return null;

  try {
    return JSON.parse(value);
  } catch {
    return null;
  }
}

export function isAuthenticated() {
  return Boolean(sessionStorage.getItem(TOKEN_KEY));
}

export function logout() {
  sessionStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(USER_KEY);
}

export async function loginWithGoogle(credential) {
  const result = await request('/api/auth/google', {
    method: 'POST',
    body: JSON.stringify({ credential }),
  });

  if (!result.access_token || !result.user) {
    throw new Error('Login response was incomplete.');
  }

  sessionStorage.setItem(TOKEN_KEY, result.access_token);
  sessionStorage.setItem(USER_KEY, JSON.stringify(result.user));

  return result;
}

// ============================================================
// General request helper
// ============================================================

async function request(path, options = {}) {
  const headers = authHeaders(options.headers || {});
  const isFormData =
    typeof FormData !== 'undefined' && options.body instanceof FormData;

  if (
    !isFormData &&
    options.body !== undefined &&
    !headers.has('Content-Type')
  ) {
    headers.set('Content-Type', 'application/json');
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({
      detail: res.statusText,
    }));

    if (res.status === 401) {
      logout();
    }

    throw new Error(error.detail || 'Request failed');
  }

  return res.json();
}

// ============================================================
// Legacy onboarding
// Do not use this for Google-authenticated session creation.
// ============================================================

export async function onboard({ name, age, gender }) {
  return request('/api/onboard', {
    method: 'POST',
    body: JSON.stringify({
      name,
      age: Number(age),
      gender,
    }),
  });
}

// ============================================================
// Chat
// ============================================================

export async function sendMessage(sessionId, message) {
  return request('/api/chat', {
    method: 'POST',
    body: JSON.stringify({
      session_id: sessionId,
      message,
    }),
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

// Use this function instead of a normal <a href> for PDF downloads.
// A normal link cannot automatically attach the Bearer token.
export async function downloadReportPdf(sessionId) {
  const res = await fetch(
    `${API_BASE}/api/report/download/${sessionId}`,
    { headers: authHeaders() },
  );

  if (!res.ok) {
    const error = await res.json().catch(() => ({
      detail: res.statusText,
    }));

    if (res.status === 401) logout();

    throw new Error(error.detail || 'Unable to download report');
  }

  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');

  link.href = url;
  link.download = `Lifelink_Report_${sessionId.slice(0, 8)}.pdf`;
  document.body.appendChild(link);
  link.click();
  link.remove();

  setTimeout(() => URL.revokeObjectURL(url), 60000);
}

// Retained for compatibility with existing imports.
// Protected downloads should use downloadReportPdf().
export function getReportDownloadUrl(sessionId) {
  return `${API_BASE}/api/report/download/${sessionId}`;
}

// ============================================================
// ECG Scanner
// ============================================================

export async function uploadECG(sessionId, imageFile) {
  const formData = new FormData();
  formData.append('session_id', sessionId);
  formData.append('file', imageFile);

  const res = await fetch(`${API_BASE}/api/ecg/predict`, {
    method: 'POST',
    headers: authHeaders(),
    body: formData,
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    if (res.status === 401) logout();
    throw new Error(error.detail || 'ECG prediction failed');
  }

  return res.json();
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

// The backend identifies the user from the token.
// Never send a user_id supplied by the browser.
export async function listSessions() {
  return request('/api/sessions');
}

export async function createSession() {
  return request('/api/sessions', { method: 'POST' });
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
    headers: authHeaders(),
    body: formData,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({
      detail: res.statusText,
    }));

    throw new Error(err.detail || 'STT failed');
  }

  return res.json();
}

// ============================================================
// Voice — TTS
// ============================================================

// let currentAudio = null;

// export async function speakText(text) {
//   stopSpeaking();

//   const res = await fetch(`${API_BASE}/api/tts`, {
//     method: 'POST',
//     headers: authHeaders({
//       'Content-Type': 'application/json',
//     }),
//     body: JSON.stringify({ text }),
//   });

//   if (!res.ok) {
//     throw new Error('TTS failed');
//   }

//   const blob = await res.blob();
//   const url = URL.createObjectURL(blob);

//   currentAudio = new Audio(url);
//   currentAudio.play();

//   currentAudio.onended = () => {
//     URL.revokeObjectURL(url);
//     currentAudio = null;
//   };

//   return currentAudio;
// }

// export function stopSpeaking() {
//   if (currentAudio) {
//     currentAudio.pause();
//     currentAudio.currentTime = 0;
//     currentAudio = null;
//   }
// }








// ============================================================
// Voice — TTS
// ============================================================
function formatTextForSpeech(text) {
  return String(text || '')
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
    .replace(/^#{1,6}\s+/gm, '')
    .replace(/\*\*(.*?)\*\*/g, '$1')
    .replace(/__(.*?)__/g, '$1')
    .replace(/\*([^*]+)\*/g, '$1')
    .replace(/_([^_]+)_/g, '$1')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/^\s*[-*+]\s+/gm, '')
    .replace(/^\s*\d+\.\s+/gm, '')
    .replace(/^\s*>\s?/gm, '')
    .replace(/\n{2,}/g, '. ')
    .replace(/\n/g, '. ')
    .replace(/\s+/g, ' ')
    .trim();
}




let currentAudio = null;
let currentAudioUrl = null;

export async function speakText(text) {
  stopSpeaking();

  const res = await fetch(`${API_BASE}/api/tts`, {
    method: 'POST',
    headers: authHeaders({
      'Content-Type': 'application/json',
    }),
    body: JSON.stringify({ text: formatTextForSpeech(text) }),
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({
      detail: res.statusText,
    }));

    throw new Error(error.detail || 'TTS failed');
  }

  const blob = await res.blob();

  if (!blob.size) {
    throw new Error('TTS returned an empty audio file.');
  }

  currentAudioUrl = URL.createObjectURL(blob);
  currentAudio = new Audio(currentAudioUrl);

  const audio = currentAudio;

  audio.onended = () => {
    if (currentAudio === audio) {
      currentAudio = null;

      if (currentAudioUrl) {
        URL.revokeObjectURL(currentAudioUrl);
        currentAudioUrl = null;
      }
    }
  };

  audio.onerror = () => {
    console.error('Audio playback failed.', {
      audioError: audio.error,
      blobType: blob.type,
      blobSize: blob.size,
    });
  };

  try {
    await audio.play();
    return audio;
  } catch (error) {
    if (currentAudio === audio) {
      stopSpeaking();
    }

    console.error('Unable to play assistant speech:', error);
    throw error;
  }
}

export function stopSpeaking() {
  if (currentAudio) {
    currentAudio.pause();
    currentAudio.currentTime = 0;
    currentAudio = null;
  }

  if (currentAudioUrl) {
    URL.revokeObjectURL(currentAudioUrl);
    currentAudioUrl = null;
  }
}
