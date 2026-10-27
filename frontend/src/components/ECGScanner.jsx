import { useState, useRef, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { uploadECG } from '../api'

export default function ECGScanner() {
  const navigate = useNavigate()
  const fileInputRef = useRef(null)

  const session = (() => {
    try { return JSON.parse(sessionStorage.getItem('healthcare_session') || 'null') }
    catch { return null }
  })()

  const [dragging, setDragging] = useState(false)
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState(null)
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!session) navigate('/', { replace: true })
  }, [])

  const pickFile = (f) => {
    if (!f || !f.type.startsWith('image/')) { setError('Please select an image file (JPG, PNG, etc.)'); return }
    if (f.size > 10 * 1024 * 1024) { setError('Image must be 10 MB or smaller.'); return }
    setFile(f); setError(''); setResult(null)
    const reader = new FileReader()
    reader.onload = (e) => setPreview(e.target.result)
    reader.readAsDataURL(f)
  }

  const handleDrop = (e) => { e.preventDefault(); setDragging(false); const d = e.dataTransfer.files[0]; if (d) pickFile(d) }
  const handleFileChange = (e) => { const s = e.target.files[0]; if (s) pickFile(s) }

  const handleAnalyze = async () => {
    if (!file) return
    setLoading(true); setError(''); setResult(null)
    try { const data = await uploadECG(session.session_id, file); setResult(data) }
    catch (err) { setError(err.message || 'ECG analysis failed. Please try again.') }
    finally { setLoading(false) }
  }

  const reset = () => {
    setFile(null); setPreview(null); setResult(null); setError('')
    if (fileInputRef.current) fileInputRef.current.value = ''
  }

  const getSeverityColor = (cls) => {
    if (!cls) return 'var(--text-secondary)'
    const l = cls.toLowerCase()
    if (l.includes('normal') || l.includes('healthy')) return 'var(--success)'
    if (l.includes('atrial') || l.includes('block') || l.includes('st') || l.includes('ventricular')) return 'var(--danger)'
    return 'var(--warning)'
  }

  if (!session) return null

  return (
    <div className="ecg-page">
      <div className="ecg-orb ecg-orb-1" />
      <div className="ecg-orb ecg-orb-2" />

      <header className="ecg-header">
        <button className="ecg-back-btn" onClick={() => navigate('/chat')}>← Back to Chat</button>
        <div className="ecg-header-title">
          <span className="ecg-header-icon">🫀</span>
          <span>ECG Scanner</span>
        </div>
        <div className="ecg-header-badge">{session.name}</div>
      </header>

      <main className="ecg-main">
        <div className="ecg-card">
          <div className="ecg-card-title">ECG Image Analysis</div>
          <p className="ecg-card-sub">
            Upload an ECG strip image. Our MobileNetV2 model will classify the rhythm and flag abnormalities for your clinician review.
          </p>

          {!result && (
            <div
              className={'ecg-dropzone' + (dragging ? ' dragging' : '') + (file ? ' has-file' : '')}
              onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
              onDragLeave={() => setDragging(false)}
              onDrop={handleDrop}
              onClick={() => !file && fileInputRef.current?.click()}
            >
              {preview
                ? <img src={preview} alt="ECG preview" className="ecg-preview-img" />
                : <>
                    <div className="ecg-dropzone-icon">📂</div>
                    <div className="ecg-dropzone-text">Drag &amp; drop an ECG image here</div>
                    <div className="ecg-dropzone-hint">or click to browse — JPG, PNG, up to 10 MB</div>
                  </>
              }
              <input ref={fileInputRef} type="file" accept="image/*" style={{ display: 'none' }} onChange={handleFileChange} />
            </div>
          )}

          {file && !result && (
            <div className="ecg-file-info">
              <span>📎 {file.name}</span>
              <button className="ecg-remove-btn" onClick={reset}>✕ Remove</button>
            </div>
          )}

          {error && <div className="ecg-error" role="alert">⚠️ {error}</div>}

          {file && !result && !loading && (
            <button className="ecg-analyze-btn" onClick={handleAnalyze}>🔬 Analyse ECG</button>
          )}

          {loading && (
            <div className="ecg-loading">
              <div className="ecg-spinner" />
              <div className="ecg-loading-text">Analysing your ECG image…</div>
            </div>
          )}

          {result && (
            <div className="ecg-result">
              {preview && <img src={preview} alt="Analysed ECG" className="ecg-result-img" />}

              <div className="ecg-result-primary">
                <div className="ecg-result-label">Predicted Rhythm</div>
                <div className="ecg-result-class" style={{ color: getSeverityColor(result.predicted_class) }}>
                  {result.predicted_class}
                </div>
                <div className="ecg-result-score">
                  Confidence: {((result.model_score ?? 0) * 100).toFixed(1)}%
                </div>
              </div>

              {result.class_scores && (
                <div className="ecg-scores">
                  <div className="ecg-scores-title">All Class Probabilities</div>
                  {Object.entries(result.class_scores).sort(([,a],[,b]) => b - a).map(([cls, score]) => (
                    <div key={cls} className="ecg-score-row">
                      <span className="ecg-score-label">{cls}</span>
                      <div className="ecg-score-bar-wrap">
                        <div className="ecg-score-bar" style={{ width: `${(score*100).toFixed(1)}%`, background: getSeverityColor(cls) }} />
                      </div>
                      <span className="ecg-score-pct">{(score*100).toFixed(1)}%</span>
                    </div>
                  ))}
                </div>
              )}

              {result.disclaimer && <div className="ecg-disclaimer">⚕️ {result.disclaimer}</div>}

              <div className="ecg-result-actions">
                <button className="ecg-btn-secondary" onClick={reset}>🔄 Scan Another</button>
                <button className="ecg-btn-primary" onClick={() => navigate('/chat')}>💬 Discuss with AI</button>
              </div>
            </div>
          )}
        </div>
      </main>
    </div>
  )
}
