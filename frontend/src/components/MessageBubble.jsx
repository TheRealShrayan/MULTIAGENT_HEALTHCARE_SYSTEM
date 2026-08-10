import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

export default function MessageBubble({ message, session }) {
  const isUser = message.speaker === 'user'

  return (
    <div className={`message ${isUser ? 'user' : 'assistant'}`}>
      {/* Avatar */}
      <div className="message-avatar">
        {isUser ? (
          session?.name?.[0]?.toUpperCase() || '?'
        ) : (
          '🤖'
        )}
      </div>

      {/* Content */}
      <div className="message-content">
        {!isUser && message.agent_name && (
          <div className="message-agent">
            {message.agent_name === 'healthcare'
              ? '🩺 Healthcare AI'
              : message.agent_name === 'system'
              ? '⚙️ System'
              : `🔬 ${message.agent_name}`}
          </div>
        )}

        {isUser ? (
          <span>{message.message}</span>
        ) : (
          <ReactMarkdown remarkPlugins={[remarkGfm]}>
            {message.message}
          </ReactMarkdown>
        )}
      </div>
    </div>
  )
}
