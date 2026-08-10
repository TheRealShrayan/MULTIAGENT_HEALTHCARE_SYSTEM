import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { onboard } from '../api'

export default function Onboarding() {
  const navigate = useNavigate()
  const [form, setForm] = useState({ name: '', age: '', gender: '' })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const isValid = form.name.trim() && form.age && Number(form.age) > 0 && form.gender

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!isValid) return

    setLoading(true)
    setError('')

    try {
      const data = await onboard({
        name: form.name.trim(),
        age: Number(form.age),
        gender: form.gender,
      })

      // Store session info for the chat page
      sessionStorage.setItem(
        'healthcare_session',
        JSON.stringify({
          user_id: data.user_id,
          session_id: data.session_id,
          name: data.name,
          age: data.age,
          gender: data.gender,
        })
      )

      navigate('/chat')
    } catch (err) {
      setError(err.message || 'Failed to start session. Is the backend running?')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="onboarding-page">
      <form className="onboarding-card" onSubmit={handleSubmit}>
        {/* Icon */}
        <div className="onboarding-icon">🏥</div>

        {/* Title */}
        <h1 className="onboarding-title">Healthcare AI Assistant</h1>
        <p className="onboarding-subtitle">
          AI-powered multi-agent health consultation
        </p>

        {/* Name */}
        <div className="form-group">
          <label className="form-label" htmlFor="name">Full Name</label>
          <input
            id="name"
            className="form-input"
            type="text"
            placeholder="Enter your name"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            autoFocus
          />
        </div>

        {/* Age */}
        <div className="form-group">
          <label className="form-label" htmlFor="age">Age</label>
          <input
            id="age"
            className="form-input"
            type="number"
            min="1"
            max="150"
            placeholder="Enter your age"
            value={form.age}
            onChange={(e) => setForm({ ...form, age: e.target.value })}
          />
        </div>

        {/* Gender */}
        <div className="form-group">
          <label className="form-label" htmlFor="gender">Gender</label>
          <select
            id="gender"
            className="form-select"
            value={form.gender}
            onChange={(e) => setForm({ ...form, gender: e.target.value })}
          >
            <option value="">Select gender</option>
            <option value="Male">Male</option>
            <option value="Female">Female</option>
            <option value="Other">Other</option>
          </select>
        </div>

        {/* Error */}
        {error && (
          <p style={{ color: 'var(--danger)', fontSize: '0.85rem', marginBottom: 8 }}>
            ⚠️ {error}
          </p>
        )}

        {/* Submit */}
        <button
          type="submit"
          className="btn-primary"
          disabled={!isValid || loading}
        >
          {loading ? 'Starting Session...' : 'Begin Consultation →'}
        </button>

        {/* Footer */}
        <p className="onboarding-footer">
          ⚠️ AI assistant — not a substitute for professional medical advice
        </p>
      </form>
    </div>
  )
}
