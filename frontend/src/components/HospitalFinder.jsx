import { useState } from 'react'
import { findHospitals } from '../api'

export default function HospitalFinder({ onClose }) {
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  const handleFind = async () => {
    setLoading(true)
    setError('')
    setResult(null)
    try {
      const data = await findHospitals()
      setResult(data.result)
    } catch (err) {
      setError(err.message || 'Hospital search failed')
    } finally {
      setLoading(false)
    }
  }

  // Parse result text to extract links
  const renderResult = (text) => {
    if (!text) return null
    // Convert URLs in the text to clickable links
    const urlRegex = /(https?:\/\/[^\s)]+)/g
    const parts = text.split(urlRegex)
    return parts.map((part, i) =>
      urlRegex.test(part) ? (
        <a key={i} href={part} target="_blank" rel="noopener noreferrer">
          {part.includes('maps') ? '📍 Open in Google Maps' : part}
        </a>
      ) : (
        <span key={i}>{part}</span>
      )
    )
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        {/* Header */}
        <div className="modal-header">
          <div className="modal-title">🏥 Find Nearby Hospitals</div>
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>

        {/* Body */}
        <div className="modal-body">
          {!loading && !result && !error && (
            <div className="hospital-status">
              <div className="hospital-status-icon">📍</div>
              <p style={{ color: 'var(--text-secondary)', marginBottom: 8 }}>
                This will send a GPS location request to your <strong>Telegram</strong>.
              </p>
              <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem', marginBottom: 24 }}>
                Open Telegram on your phone and tap "Send My Exact GPS Location" when prompted.
              </p>
              <button className="btn-primary" onClick={handleFind} style={{ maxWidth: 280 }}>
                🚀 Find Hospitals
              </button>
            </div>
          )}

          {loading && (
            <div className="hospital-status">
              <div className="hospital-status-icon" style={{ animation: 'pulse 1.5s ease-in-out infinite' }}>
                📡
              </div>
              <div className="hospital-status-text">
                Waiting for your GPS location...
              </div>
              <div className="hospital-status-hint">
                📱 Check your <strong>Telegram</strong> app and tap<br />
                "Send My Exact GPS Location"
              </div>
              <div style={{ marginTop: 24 }}>
                <div className="spinner" style={{ margin: '0 auto' }} />
              </div>
            </div>
          )}

          {error && (
            <div className="hospital-status">
              <div style={{ fontSize: 48, marginBottom: 16 }}>⚠️</div>
              <p style={{ color: 'var(--danger)', marginBottom: 16 }}>{error}</p>
              <button className="btn-primary" onClick={handleFind} style={{ maxWidth: 200 }}>
                Retry
              </button>
            </div>
          )}

          {result && (
            <div className="hospital-result">
              {renderResult(result)}
            </div>
          )}
        </div>

        {/* Footer */}
        {result && (
          <div className="modal-footer">
            <button className="btn-modal" onClick={handleFind}>
              🔄 Search Again
            </button>
            <button className="btn-modal" onClick={onClose}>
              Close
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
