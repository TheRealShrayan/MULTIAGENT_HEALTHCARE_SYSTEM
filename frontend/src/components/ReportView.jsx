import { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { generateReport, getReportDownloadUrl } from '../api'

export default function ReportView({ sessionId, onClose }) {
  const [loading, setLoading] = useState(false)
  const [report, setReport] = useState(null)
  const [error, setError] = useState('')

  const handleGenerate = async () => {
    setLoading(true)
    setError('')
    try {
      const data = await generateReport(sessionId)
      setReport(data)
    } catch (err) {
      setError(err.message || 'Failed to generate report')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        {/* Header */}
        <div className="modal-header">
          <div className="modal-title">📋 Health Report Card</div>
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>

        {/* Body */}
        <div className="modal-body">
          {!report && !loading && !error && (
            <div style={{ textAlign: 'center', padding: '40px 0' }}>
              <div style={{ fontSize: 48, marginBottom: 16 }}>📊</div>
              <p style={{ color: 'var(--text-secondary)', marginBottom: 24 }}>
                Generate a comprehensive health report based on your consultation.
              </p>
              <button className="btn-primary" onClick={handleGenerate} style={{ maxWidth: 280 }}>
                Generate Report
              </button>
            </div>
          )}

          {loading && (
            <div className="spinner-container" style={{ padding: '60px 0' }}>
              <div className="spinner" />
              <div className="spinner-text">Analyzing your consultation...</div>
            </div>
          )}

          {error && (
            <div style={{ textAlign: 'center', padding: '40px 0' }}>
              <p style={{ color: 'var(--danger)', marginBottom: 16 }}>⚠️ {error}</p>
              <button className="btn-primary" onClick={handleGenerate} style={{ maxWidth: 200 }}>
                Retry
              </button>
            </div>
          )}

          {report && (
            <div className="report-markdown">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>
                {report.report_markdown}
              </ReactMarkdown>
            </div>
          )}
        </div>

        {/* Footer */}
        {report && (
          <div className="modal-footer">
            <button className="btn-modal" onClick={handleGenerate}>
              🔄 Regenerate
            </button>
            <a
              className="btn-modal primary"
              href={getReportDownloadUrl(sessionId)}
              target="_blank"
              rel="noopener noreferrer"
            >
              📥 Download PDF
            </a>
          </div>
        )}
      </div>
    </div>
  )
}
