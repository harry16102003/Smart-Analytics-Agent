import { useEffect, useMemo, useState } from 'react'
import './App.css'

const API_URL = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8002'
const EXAMPLE_QUESTIONS = [
  'How many transactions were flagged as fraud?',
  'Show a breakdown by transaction status',
  'What is the total amount of cleared transactions?',
  'Show the 10 most recent transactions',
]

const readHistory = () => {
  try {
    return JSON.parse(localStorage.getItem('analytics-question-history') ?? '[]')
  } catch {
    return []
  }
}

const formatCell = (value) => {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'number') return new Intl.NumberFormat().format(value)
  return String(value)
}

function ResultChart({ result }) {
  const chart = useMemo(() => {
    if (!result?.rows?.length || result.rows.length > 12) return null
    const labelColumn = result.columns.find((column) => typeof result.rows[0][column] === 'string')
    const valueColumn = result.columns.find((column) => typeof result.rows[0][column] === 'number')
    if (!labelColumn || !valueColumn) return null
    const max = Math.max(...result.rows.map((row) => Math.abs(row[valueColumn] ?? 0)), 1)
    return { labelColumn, valueColumn, max }
  }, [result])

  if (!chart) return null

  return (
    <section className="result-chart" aria-label={`${chart.valueColumn} by ${chart.labelColumn}`}>
      <div className="section-title-row">
        <div>
          <p className="step-label">Visualization</p>
          <h4>{chart.valueColumn.replaceAll('_', ' ')} by {chart.labelColumn.replaceAll('_', ' ')}</h4>
        </div>
      </div>
      <div className="bars">
        {result.rows.map((row, index) => (
          <div className="bar-row" key={`${row[chart.labelColumn]}-${index}`}>
            <span className="bar-label" title={formatCell(row[chart.labelColumn])}>{formatCell(row[chart.labelColumn])}</span>
            <div className="bar-track">
              <span style={{ width: `${Math.max(3, Math.abs(row[chart.valueColumn] ?? 0) / chart.max * 100)}%` }} />
            </div>
            <strong>{formatCell(row[chart.valueColumn])}</strong>
          </div>
        ))}
      </div>
    </section>
  )
}

function App() {
  const [question, setQuestion] = useState('')
  const [sqlQuery, setSqlQuery] = useState('')
  const [approvalToken, setApprovalToken] = useState('')
  const [approvalSeconds, setApprovalSeconds] = useState(0)
  const [finalAnswer, setFinalAnswer] = useState('')
  const [result, setResult] = useState(null)
  const [provider, setProvider] = useState('')
  const [history, setHistory] = useState(readHistory)
  const [activeRequest, setActiveRequest] = useState(null)
  const [error, setError] = useState('')
  const [apiStatus, setApiStatus] = useState('checking')
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), 5000)
    fetch(`${API_URL}/health`, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error('API unavailable')
        setApiStatus('ready')
      })
      .catch(() => setApiStatus('offline'))
      .finally(() => clearTimeout(timer))
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [])

  const requestJson = async (path, body) => {
    const response = await fetch(`${API_URL}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
    if (!response.ok) {
      let message = `Request failed (${response.status})`
      try {
        const data = await response.json()
        message = data.detail ?? message
      } catch {
        // Preserve the status-based fallback for non-JSON failures.
      }
      throw new Error(message)
    }
    return response.json()
  }

  const rememberQuestion = (value) => {
    const next = [value, ...history.filter((item) => item !== value)].slice(0, 5)
    setHistory(next)
    localStorage.setItem('analytics-question-history', JSON.stringify(next))
  }

  const handleGenerateSQL = async (event) => {
    event?.preventDefault()
    const cleanQuestion = question.trim()
    if (!cleanQuestion || activeRequest) return
    setActiveRequest('generate')
    setSqlQuery('')
    setApprovalToken('')
    setFinalAnswer('')
    setResult(null)
    setError('')
    try {
      const data = await requestJson('/generate-sql', { question: cleanQuestion })
      if (!data.sql_query || !data.approval_token) throw new Error('The API returned an incomplete query approval.')
      setSqlQuery(data.sql_query)
      setApprovalToken(data.approval_token)
      setApprovalSeconds(data.approval_expires_in)
      setProvider(data.provider)
      rememberQuestion(cleanQuestion)
    } catch (requestError) {
      setError(requestError.message || 'Could not connect to the analytics API.')
    } finally {
      setActiveRequest(null)
    }
  }

  const handleExecuteSQL = async () => {
    if (!sqlQuery || !approvalToken || activeRequest) return
    setActiveRequest('execute')
    setError('')
    try {
      const data = await requestJson('/execute-sql', {
        question: question.trim(),
        sql_query: sqlQuery,
        approval_token: approvalToken,
      })
      setFinalAnswer(data.final_answer)
      setResult(data.result)
      setProvider(data.provider)
    } catch (requestError) {
      setError(requestError.message || 'The query could not be executed.')
    } finally {
      setActiveRequest(null)
    }
  }

  const startOver = () => {
    setQuestion('')
    setSqlQuery('')
    setApprovalToken('')
    setFinalAnswer('')
    setResult(null)
    setError('')
  }

  const copySql = async () => {
    await navigator.clipboard.writeText(sqlQuery)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }

  const exportCsv = () => {
    if (!result?.rows?.length) return
    const escape = (value) => `"${String(value ?? '').replaceAll('"', '""')}"`
    const csv = [result.columns.map(escape).join(','), ...result.rows.map((row) => result.columns.map((column) => escape(row[column])).join(','))].join('\n')
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
    const link = document.createElement('a')
    link.href = url
    link.download = `smart-analytics-${new Date().toISOString().slice(0, 10)}.csv`
    link.click()
    URL.revokeObjectURL(url)
  }

  return (
    <main className="app-shell">
      <div className="ambient ambient-one" aria-hidden="true" />
      <div className="ambient ambient-two" aria-hidden="true" />
      <section className="analytics-card" aria-labelledby="page-title">
        <header className="app-header">
          <div className="brand-mark" aria-hidden="true"><span /><span /><span /></div>
          <div><p className="eyebrow">AI-powered insights</p><h1 id="page-title">Smart Analytics</h1></div>
          <div className={`status-pill status-${apiStatus}`}>
            <span className="status-dot" aria-hidden="true" />
            {apiStatus === 'ready' ? 'Data source ready' : apiStatus === 'offline' ? 'Data source offline' : 'Checking connection'}
          </div>
        </header>

        <div className="workspace">
          <aside className="workspace-sidebar">
            <div>
              <p className="sidebar-label">Data source</p>
              <div className="source-card"><span className="database-icon">▰</span><div><strong>Transactions</strong><small>MySQL · read only</small></div></div>
            </div>
            <div>
              <p className="sidebar-label">Suggested questions</p>
              <div className="prompt-list">
                {EXAMPLE_QUESTIONS.map((example) => <button type="button" key={example} onClick={() => setQuestion(example)}>{example}</button>)}
              </div>
            </div>
            {history.length > 0 && <div><p className="sidebar-label">Recent</p><div className="prompt-list history-list">{history.map((item) => <button type="button" key={item} onClick={() => setQuestion(item)}>{item}</button>)}</div></div>}
          </aside>

          <div className="workspace-main">
            <div className="intro"><h2>Ask your data a question.</h2><p>Get an answer you can trace back to reviewed, read-only SQL.</p></div>
            <form className="question-form" onSubmit={handleGenerateSQL}>
              <label htmlFor="analytics-question">Your question</label>
              <div className="input-row">
                <textarea id="analytics-question" rows="2" value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="e.g. How many transactions were flagged as fraud?" disabled={Boolean(activeRequest)} />
                <button className="primary-button" type="submit" disabled={!question.trim() || Boolean(activeRequest) || apiStatus !== 'ready'}>
                  {activeRequest === 'generate' ? <span className="spinner" /> : <span aria-hidden="true">✦</span>}
                  {activeRequest === 'generate' ? 'Thinking' : 'Ask AI'}
                </button>
              </div>
            </form>

            {error && <div className="message error-message" role="alert"><span className="message-icon">!</span><div><strong>Something went wrong</strong><p>{error}</p></div></div>}

            {sqlQuery && !finalAnswer && <section className="review-panel" aria-labelledby="review-title">
              <div className="review-heading"><span className="shield-icon">✓</span><div><p className="step-label">Approval required</p><h3 id="review-title">Review generated SQL</h3></div><button className="copy-button" type="button" onClick={copySql}>{copied ? 'Copied' : 'Copy SQL'}</button></div>
              <p className="review-copy">This signed approval expires in {Math.round(approvalSeconds / 60)} minutes and only applies to the exact query shown.</p>
              <pre><code>{sqlQuery}</code></pre>
              <div className="review-actions"><button className="secondary-button" type="button" onClick={startOver} disabled={Boolean(activeRequest)}>Cancel</button><button className="approve-button" type="button" onClick={handleExecuteSQL} disabled={Boolean(activeRequest)}>{activeRequest === 'execute' && <span className="spinner" />}{activeRequest === 'execute' ? 'Running query' : 'Approve & run'}{activeRequest !== 'execute' && <span>→</span>}</button></div>
            </section>}

            {finalAnswer && <div className="results-stack">
              <section className="answer-panel" aria-labelledby="answer-title"><div className="answer-icon">✦</div><div><p className="step-label">Analysis complete</p><h3 id="answer-title">Your answer</h3><p className="answer-text">{finalAnswer}</p><div className="result-meta"><span>{result?.row_count ?? 0} rows</span><span>{result?.duration_ms ?? 0} ms</span><span>{provider} summary</span>{result?.limited && <span>Result limited</span>}</div></div></section>
              <ResultChart result={result} />
              {result && <section className="table-panel"><div className="section-title-row"><div><p className="step-label">Query result</p><h4>Result data</h4></div><button className="secondary-button" type="button" onClick={exportCsv} disabled={!result.rows.length}>Export CSV</button></div><div className="table-scroll"><table><thead><tr>{result.columns.map((column) => <th key={column}>{column.replaceAll('_', ' ')}</th>)}</tr></thead><tbody>{result.rows.map((row, rowIndex) => <tr key={rowIndex}>{result.columns.map((column) => <td key={column}>{formatCell(row[column])}</td>)}</tr>)}</tbody></table>{!result.rows.length && <p className="empty-table">No matching rows</p>}</div></section>}
              <button className="new-question-button" type="button" onClick={startOver}>Ask another question →</button>
            </div>}
          </div>
        </div>
      </section>
      <p className="footer-note">Read-only access · Signed approvals · Bounded results</p>
    </main>
  )
}

export default App
