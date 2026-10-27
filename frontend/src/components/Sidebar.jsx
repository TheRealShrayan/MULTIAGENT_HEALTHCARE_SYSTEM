import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { listSessions, logout } from '../api'

export default function Sidebar({
  session,
  onNewChat,
  onOpenReport,
  onOpenHospital,
  onSessionSwitch,
}) {
  const navigate = useNavigate()
  const [sessions, setSessions] = useState([])

  // Load sessions on mount and when session changes
  useEffect(() => {
    if (session?.user_id) {
      listSessions(session.user_id)
        .then(setSessions)
        .catch(() => setSessions([]))
    }
  }, [session?.user_id, session?.session_id])

  const formatTime = (dateStr) => {
    try {
      const d = new Date(dateStr)
      const now = new Date()
      const diff = now - d
      if (diff < 60000) return 'Just now'
      if (diff < 3600000) return `${Math.floor(diff / 60000)}m ago`
      if (diff < 86400000) return `${Math.floor(diff / 3600000)}h ago`
      return d.toLocaleDateString()
    } catch {
      return ''
    }
  }

  const handleLogout = () => {
    logout()
    sessionStorage.removeItem('healthcare_session')
    navigate('/', { replace: true })
  }

  return (
    <aside className="sidebar">
      {/* Patient Card */}
      <div className="sidebar-header">
        <div className="patient-card">
          <div className="patient-avatar">
            {session?.name?.[0]?.toUpperCase() || '?'}
          </div>
          <div className="patient-info">
            <div className="patient-name">{session?.name || 'Patient'}</div>
            <div className="patient-meta">
              <span>{session?.age} yrs</span>
              <span>•</span>
              <span>{session?.gender}</span>
            </div>
          </div>
        </div>
      </div>

      {/* Action Buttons */}
      <div className="sidebar-actions">
        <button className="btn-sidebar accent" onClick={onNewChat}>
          ➕ New Consultation
        </button>
        <button className="btn-sidebar" onClick={() => navigate('/ecg')}>
          🫀 ECG Scanner
        </button>
      </div>

      {/* Session History */}
      <div className="sidebar-sessions">
        <div className="sessions-label">Session History</div>
        {sessions.length === 0 ? (
          <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', padding: '8px 0' }}>
            No previous sessions
          </div>
        ) : (
          sessions.map((s) => (
            <div
              key={s.id}
              className={`session-item ${s.id === session?.session_id ? 'active' : ''}`}
              onClick={() => onSessionSwitch(s.id)}
            >
              <div className="session-item-title">
                💬 {s.title || 'Consultation'}
              </div>
              <div className="session-item-time">{formatTime(s.created_at)}</div>
            </div>
          ))
        )}
      </div>

      {/* Bottom Actions */}
      <div className="sidebar-bottom">
        <button className="btn-sidebar" onClick={onOpenReport}>
          📋 Generate Report
        </button>
        <button className="btn-sidebar danger" onClick={onOpenHospital}>
          🏥 Find Nearby Hospitals
        </button>
        <button className="btn-sidebar danger" onClick={handleLogout}>
          🚪 Logout
        </button>
      </div>
    </aside>
  )
}
