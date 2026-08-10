import { useState, useRef } from 'react'
import { transcribeAudio } from '../api'

export default function VoiceButton({ onTranscription, disabled }) {
  const [isRecording, setIsRecording] = useState(false)
  const [isTranscribing, setIsTranscribing] = useState(false)
  const mediaRecorderRef = useRef(null)
  const chunksRef = useRef([])
  const streamRef = useRef(null)

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          sampleRate: 16000,
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
        },
      })
      streamRef.current = stream

      // Try webm first, fall back to default
      const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
        ? 'audio/webm;codecs=opus'
        : ''

      const mediaRecorder = new MediaRecorder(stream, mimeType ? { mimeType } : {})
      mediaRecorderRef.current = mediaRecorder
      chunksRef.current = []

      mediaRecorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data)
      }

      mediaRecorder.onstop = async () => {
        // Stop all tracks
        stream.getTracks().forEach((t) => t.stop())

        if (chunksRef.current.length === 0) return

        const blob = new Blob(chunksRef.current, {
          type: mimeType || 'audio/webm',
        })

        setIsTranscribing(true)
        try {
          const result = await transcribeAudio(blob)
          if (result.text) {
            onTranscription(result.text)
          }
        } catch (err) {
          console.error('STT error:', err)
        } finally {
          setIsTranscribing(false)
        }
      }

      mediaRecorder.start()
      setIsRecording(true)
    } catch (err) {
      console.error('Microphone access denied:', err)
      alert('Microphone access is required for voice input. Please allow microphone access.')
    }
  }

  const stopRecording = () => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      mediaRecorderRef.current.stop()
    }
    setIsRecording(false)
  }

  const handleClick = () => {
    if (disabled || isTranscribing) return
    if (isRecording) {
      stopRecording()
    } else {
      startRecording()
    }
  }

  return (
    <button
      className={`btn-icon ${isRecording ? 'recording' : ''}`}
      onClick={handleClick}
      disabled={disabled || isTranscribing}
      title={
        isTranscribing
          ? 'Transcribing...'
          : isRecording
          ? 'Stop recording'
          : 'Start voice input'
      }
    >
      {isTranscribing ? (
        <span style={{ fontSize: 14 }}>⏳</span>
      ) : isRecording ? (
        <span style={{ fontSize: 14 }}>⏹️</span>
      ) : (
        <span style={{ fontSize: 18 }}>🎙️</span>
      )}
    </button>
  )
}
