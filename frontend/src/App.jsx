import { useState, useEffect } from 'react'
import './App.css'

const API_URL = 'http://localhost:8000/api'

function App() {
  const [status, setStatus] = useState('connecting...')

  useEffect(() => {
    fetch(`${API_URL}/health/`)
      .then(res => res.json())
      .then(data => setStatus(data.status))
      .catch(() => setStatus('offline'))
  }, [])

  return (
    <div className="app">
      <h1>Smart Health Data Mapping</h1>
      <p>Backend: <strong>{status}</strong></p>
    </div>
  )
}

export default App
