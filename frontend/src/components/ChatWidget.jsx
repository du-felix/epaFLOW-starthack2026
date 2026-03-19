import { useState, useRef, useEffect } from 'react'
import { llmChat, getLlmStatus } from '../api'

const SYSTEM_PROMPT = `You are a helpful assistant embedded in the epaFLOW Smart Health Data Mapping application.

The app ingests healthcare data from multiple sources (CSV, Excel, PDF, free-text) and maps it into the epaFLOW unified target database schema. It runs fully offline (on-premises).

Key features:
- Import Pipeline: Upload files (CSV/XLSX/PDF). The app normalizes them, detects corrupt rows, and lets the user choose clean rows only or all rows before mapping.
- Normalize & Flag: Shows each row's validation status, flags missing values, type errors.
- Column Mapping: Maps source columns to the epaFLOW target schema (7 tables: tbCaseData, tbImportAcData, tbImportLabsData, tbImportIcd10Data, tbImportDeviceMotionData, tbImportDevice1HzMotionData, tbImportMedicationInpatientData, tbImportNursingDailyReportsData).
- Database: Browse records saved to the local SQLite database.
- Validation: Cross-validation tests against ground truth.
- AI Integration: Configure the local Ollama model; run LLM analysis on nursing notes and anomaly detection.
- Analytics: Dashboard with import stats, data quality, clinic breakdown.
- API Access: REST API for programmatic access.
- Error Log: All normalization and import errors.

Schema conventions:
- case_id formats like CASE-0135, 0135, 135 all normalize to integer 135
- Null values: NULL, Missing, unknow, NaN, N/A → treated as NULL
- Mandatory fields: case_id and patient_id must exist, else row is dropped
- epaAC item codes: E0I### = initial/demographic, E2I### = assessment items

Be concise and practical.`

export default function ChatWidget() {
  const [open, setOpen] = useState(false)
  const [messages, setMessages] = useState([
    { role: 'assistant', content: 'Hi! Ask me how to use the app or about your health data.' },
  ])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [status, setStatus] = useState(null) // null | {available, model}
  const bottomRef = useRef(null)
  const inputRef = useRef(null)

  useEffect(() => {
    if (!open) return
    getLlmStatus()
      .then(setStatus)
      .catch(() => setStatus({ available: false, model: null }))
    inputRef.current?.focus()
  }, [open])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  const send = async () => {
    const text = input.trim()
    if (!text || loading) return
    setInput('')

    const userMsg = { role: 'user', content: text }
    const history = [...messages, userMsg]
    setMessages(history)
    setLoading(true)

    const model = localStorage.getItem('ollamaModel') || undefined
    const chatMessages = [{ role: 'system', content: SYSTEM_PROMPT }, ...history]

    try {
      const res = await llmChat({ messages: chatMessages, model })
      setMessages([...history, { role: 'assistant', content: res.reply }])
    } catch (e) {
      const errText = e.message?.includes('503')
        ? 'Ollama is not running or no model is installed. Go to AI Integration → Models tab to set up.'
        : `Error: ${e.message}`
      setMessages([...history, { role: 'assistant', content: errText }])
    }
    setLoading(false)
  }

  const onKey = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      send()
    }
  }

  const clear = () => {
    setMessages([{ role: 'assistant', content: 'Hi! Ask me how to use the app or about your health data.' }])
  }

  const selectedModel = localStorage.getItem('ollamaModel') || 'phi4-mini'

  return (
    <>
      <button
        className={`chat-bubble ${open ? 'open' : ''}`}
        onClick={() => setOpen((o) => !o)}
        title="Ask AI"
      >
        {open ? (
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" width="20" height="20">
            <path d="M18 6L6 18M6 6l12 12" />
          </svg>
        ) : (
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" width="22" height="22">
            <path d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z" />
          </svg>
        )}
      </button>

      {open && (
        <div className="chat-window">
          <div className="chat-header">
            <div className="chat-header-left">
              <span className="chat-header-icon">◉</span>
              <div>
                <div className="chat-header-title">AI Assistant</div>
                <div className="chat-header-sub">
                  {status === null
                    ? 'Connecting…'
                    : status.available
                      ? selectedModel
                      : 'Ollama offline — go to AI Integration'}
                </div>
              </div>
            </div>
            <button className="chat-clear-btn" onClick={clear} title="Clear chat">↺</button>
          </div>

          <div className="chat-messages">
            {messages.map((m, i) => (
              <div key={i} className={`chat-msg ${m.role}`}>
                {m.role === 'assistant' && <div className="chat-avatar">AI</div>}
                <div className="chat-bubble-msg">{m.content}</div>
              </div>
            ))}
            {loading && (
              <div className="chat-msg assistant">
                <div className="chat-avatar">AI</div>
                <div className="chat-bubble-msg">
                  <div className="chat-typing">
                    <span /><span /><span />
                  </div>
                </div>
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          <div className="chat-input-row">
            <textarea
              ref={inputRef}
              className="chat-input"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={onKey}
              placeholder="Ask about the app or your data…"
              rows={1}
              disabled={loading}
            />
            <button
              className="chat-send-btn"
              onClick={send}
              disabled={!input.trim() || loading}
              title="Send"
            >
              ↑
            </button>
          </div>
        </div>
      )}
    </>
  )
}
