import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { GoogleLogin } from '@react-oauth/google'
import {
  loginWithGoogle,
  listSessions,
  createSession,
  getAuthenticatedUser,
  isAuthenticated,
} from '../api'

export default function Onboarding() {
  const navigate = useNavigate()
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function openUserSession(user) {
    const sessions = await listSessions()
    const session = sessions.length > 0
      ? sessions[0]
      : await createSession()

    sessionStorage.setItem(
      'healthcare_session',
      JSON.stringify({
        user_id: user.id,
        session_id: session.id,
        name: user.name || '',
        age: null,
        gender: null,
      }),
    )

    navigate('/chat', { replace: true })
  }

  // Restore the authenticated user's session after returning to this page.
  useEffect(() => {
    if (!isAuthenticated()) return

    let cancelled = false

    async function restore() {
      try {
        const user = getAuthenticatedUser()
        if (user) {
          await openUserSession(user)
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || 'Could not restore your session.')
        }
      }
    }

    restore()

    return () => {
      cancelled = true
    }
  }, [navigate])

  async function handleGoogleSuccess(response) {
    if (!response.credential) {
      setError('Google did not return a sign-in credential.')
      return
    }

    setLoading(true)
    setError('')

    try {
      // Backend verifies Google's identity and returns our application token.
      const result = await loginWithGoogle(response.credential)
      await openUserSession(result.user)
    } catch (err) {
      setError(err.message || 'Google sign-in failed. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="onboarding-page">

      {/* Left branding panel */}
      <div className="onboarding-left">
        <div className="onboarding-brand">
          <div className="onboarding-logo-wrap">
            <div className="onboarding-logo">🩺</div>
          </div>
          <h1 className="onboarding-title">Lifelink AI</h1>
          <p className="onboarding-tagline">
            Your intelligent multi-agent health companion
          </p>
        </div>

        <ul className="onboarding-features">
          {[
            { icon: '🫀', label: 'ECG Image Analysis', sub: 'MobileNetV2 rhythm classifier' },
            { icon: '💊', label: 'Medication Guidance', sub: 'Drug-allergy contraindication checks' },
            { icon: '🧠', label: 'Specialist Agents', sub: 'Cardiology · Pharmacology · Emergency' },
            { icon: '📋', label: 'PDF Health Reports', sub: 'Shareable consultation summaries' },
            { icon: '🏥', label: 'Hospital Finder', sub: 'GPS-based emergency routing' },
            { icon: '🚑', label: 'Ambulance Assistance', sub: 'Confirmation-based emergency dialer' },
          ].map(({ icon, label, sub }) => (
            <li key={label} className="onboarding-feature-item">
              <span className="onboarding-feature-icon">{icon}</span>
              <span>
                <strong>{label}</strong>
                <span className="onboarding-feature-sub"> — {sub}</span>
              </span>
            </li>
          ))}
        </ul>

        <p className="onboarding-disclaimer">
          ⚕️ AI outputs are for informational purposes only.<br />
          Always consult a qualified healthcare professional.
        </p>
      </div>

      {/* Right sign-in panel */}
      <div className="onboarding-right">
        <div className="onboarding-card">
          <div className="onboarding-card-header">
            <div className="onboarding-icon">💙</div>
            <h2 className="onboarding-card-title">Welcome back</h2>
            <p className="onboarding-card-sub">
              Sign in securely with your Google account.<br />
              Your sessions are saved and restored automatically.
            </p>
          </div>

          <div className="onboarding-google-wrap">
            {loading ? (
              <div className="onboarding-signing-in">
                <div className="spinner" style={{ width: 28, height: 28 }} />
                <span>Signing you in…</span>
              </div>
            ) : (
              <GoogleLogin
                onSuccess={handleGoogleSuccess}
                onError={() => setError('Google sign-in was unsuccessful.')}
                text="continue_with"
                shape="rectangular"
                theme="outline"
                width="280"
              />
            )}
          </div>

          {error && (
            <p role="alert" className="onboarding-error">
              ⚠️ {error}
            </p>
          )}

          <p className="onboarding-footer">
            No email/password account needed — Google sign-in only.
          </p>
        </div>
      </div>
    </div>
  )
}