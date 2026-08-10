export default function Header({ session, voiceMode, onToggleVoice }) {
  return (
    <header className="header">
      <div className="header-left">
        <div className="header-logo">🩺</div>
        <h1 className="header-title">Healthcare AI</h1>
      </div>

      <div className="header-right">
        {/* Voice Mode Toggle */}
        <div className="voice-toggle">
          <span className="voice-toggle-label">
            {voiceMode ? '🔊' : '🔇'} Voice
          </span>
          <div
            className={`toggle-switch ${voiceMode ? 'active' : ''}`}
            onClick={onToggleVoice}
            role="switch"
            aria-checked={voiceMode}
            tabIndex={0}
          />
        </div>

        {/* Patient Badge */}
        {session?.name && (
          <div className="header-badge">
            {session.name}
          </div>
        )}
      </div>
    </header>
  )
}
