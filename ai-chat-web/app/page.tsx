'use client'
import { useState, useRef, useEffect } from 'react'
import { marked, Renderer } from 'marked'

// 自訂 renderer：程式碼區塊加複製按鈕
const renderer = new Renderer()
renderer.code = ({ text, lang }) => {
  const id = `code-${Math.random().toString(36).slice(2, 8)}`
  const langLabel = lang ? `<span class="code-lang">${lang}</span>` : ''
  return `
<div class="code-block">
  <div class="code-header">
    ${langLabel}
    <button class="copy-btn" onclick="
      navigator.clipboard.writeText(document.getElementById('${id}').innerText).then(() => {
        this.textContent = '✅ 已複製';
        setTimeout(() => this.textContent = '📋 複製', 2000);
      });
    ">📋 複製</button>
  </div>
  <pre><code id="${id}">${text.replace(/</g, '&lt;').replace(/>/g, '&gt;')}</code></pre>
</div>`
}
marked.use({ renderer })

type Message = { role: 'user' | 'assistant'; content: string }
type Prompt = { id: string; name: string; content: string }

const DEFAULT_PROMPTS: Prompt[] = [
  { id: '1', name: '預設助手', content: 'You are a helpful assistant.' },
  { id: '2', name: '台股分析師', content: '你是一位資深台股分析師，請分析技術面、籌碼面、基本面，最後給出買進價格、停損價格、目標價格。' },
  { id: '3', name: '程式助手', content: '你是一位全端工程師，擅長 TypeScript、React、.NET。請提供完整可執行的程式碼，並解釋重要邏輯。' },
  { id: '4', name: '英文翻譯', content: '你是專業翻譯，請將使用者輸入的中文翻譯成自然流暢的英文，或將英文翻譯成繁體中文。' },
]

const MODELS = [
  { id: 'claude-sonnet-4-6', name: 'Claude Sonnet 4.6' },
  { id: 'gpt-5.4-mini', name: 'GPT-5.4 Mini' },
]

export default function Home() {
  const [step, setStep] = useState<'login' | 'code' | 'chat'>('login')
  const [email, setEmail] = useState('')
  const [code, setCode] = useState('')
  const [token, setToken] = useState('')
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [selectedPrompt, setSelectedPrompt] = useState<Prompt>(DEFAULT_PROMPTS[0])
  const [selectedModel, setSelectedModel] = useState(MODELS[0].id)
  const [prompts, setPrompts] = useState<Prompt[]>(DEFAULT_PROMPTS)
  const [showPromptMgr, setShowPromptMgr] = useState(false)
  const [newPrompt, setNewPrompt] = useState({ name: '', content: '' })
  const [streaming, setStreaming] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages, streaming])

  const sendEmail = async () => {
    setLoading(true); setError('')
    const res = await fetch('/api/auth', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email }) })
    setLoading(false)
    if (res.ok) setStep('code')
    else setError('此 email 不允許登入')
  }

  const verifyCode = async () => {
    setLoading(true); setError('')
    const res = await fetch('/api/auth', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, code }) })
    setLoading(false)
    if (res.ok) { const d = await res.json(); setToken(d.token); setStep('chat') }
    else setError('驗證碼錯誤或已過期')
  }

  const sendMessage = async () => {
    if (!input.trim() || streaming) return
    const userMsg: Message = { role: 'user', content: input.trim() }
    const newMessages = [...messages, userMsg]
    setMessages(newMessages)
    setInput('')
    setStreaming(true)

    const assistantMsg: Message = { role: 'assistant', content: '' }
    setMessages([...newMessages, assistantMsg])

    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
        body: JSON.stringify({ messages: newMessages, systemPrompt: selectedPrompt.content, model: selectedModel }),
      })
      if (!res.ok) { setError('AI 回覆失敗'); setStreaming(false); return }

      const reader = res.body!.getReader()
      const decoder = new TextDecoder()
      let full = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        const text = decoder.decode(value)
        full += text
        setMessages(prev => {
          const m = [...prev]
          m[m.length - 1] = { role: 'assistant', content: full }
          return m
        })
      }
    } catch { setError('連線失敗') }
    setStreaming(false)
  }

  const clearChat = () => setMessages([])

  const addPrompt = () => {
    if (!newPrompt.name || !newPrompt.content) return
    const p: Prompt = { id: Date.now().toString(), ...newPrompt }
    setPrompts([...prompts, p])
    setNewPrompt({ name: '', content: '' })
  }

  const deletePrompt = (id: string) => {
    if (DEFAULT_PROMPTS.find(p => p.id === id)) return
    setPrompts(prompts.filter(p => p.id !== id))
    if (selectedPrompt.id === id) setSelectedPrompt(DEFAULT_PROMPTS[0])
  }

  if (step === 'login') return (
    <main className="min-h-screen bg-gray-950 text-white flex items-center justify-center p-4">
      <div className="w-full max-w-sm bg-gray-900 rounded-2xl p-8 shadow-xl">
        <h1 className="text-2xl font-bold mb-1">🤖 AI Chat</h1>
        <p className="text-gray-400 text-sm mb-6">輸入 email 取得驗證碼登入</p>
        <input className="w-full bg-gray-800 rounded-xl px-4 py-3 mb-3 outline-none focus:ring-2 focus:ring-blue-500"
          placeholder="your@email.com" value={email} onChange={e => setEmail(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && sendEmail()} />
        {error && <p className="text-red-400 text-sm mb-3">{error}</p>}
        <button onClick={sendEmail} disabled={loading}
          className="w-full bg-blue-600 hover:bg-blue-500 rounded-xl py-3 font-medium disabled:opacity-50">
          {loading ? '發送中...' : '發送驗證碼'}
        </button>
      </div>
    </main>
  )

  if (step === 'code') return (
    <main className="min-h-screen bg-gray-950 text-white flex items-center justify-center p-4">
      <div className="w-full max-w-sm bg-gray-900 rounded-2xl p-8 shadow-xl">
        <h1 className="text-2xl font-bold mb-1">📧 驗證碼</h1>
        <p className="text-gray-400 text-sm mb-6">驗證碼已發送至 {email}</p>
        <input className="w-full bg-gray-800 rounded-xl px-4 py-3 mb-3 text-center text-2xl tracking-widest outline-none focus:ring-2 focus:ring-blue-500"
          placeholder="000000" value={code} onChange={e => setCode(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && verifyCode()} maxLength={6} />
        {error && <p className="text-red-400 text-sm mb-3">{error}</p>}
        <button onClick={verifyCode} disabled={loading}
          className="w-full bg-blue-600 hover:bg-blue-500 rounded-xl py-3 font-medium disabled:opacity-50">
          {loading ? '驗證中...' : '登入'}
        </button>
        <button onClick={() => setStep('login')} className="w-full mt-2 text-gray-400 text-sm hover:text-white">← 重新輸入 email</button>
      </div>
    </main>
  )

  return (
    <main className="h-screen bg-gray-950 text-white flex">
      {/* 側邊欄 */}
      <aside className="w-64 bg-gray-900 flex flex-col p-4 border-r border-gray-800">
        <h1 className="text-lg font-bold mb-4">🤖 AI Chat</h1>

        {/* 模型選擇 */}
        <div className="mb-4">
          <label className="text-xs text-gray-400 mb-1 block">模型</label>
          <select value={selectedModel} onChange={e => setSelectedModel(e.target.value)}
            className="w-full bg-gray-800 rounded-lg px-3 py-2 text-sm outline-none">
            {MODELS.map(m => <option key={m.id} value={m.id}>{m.name}</option>)}
          </select>
        </div>

        {/* Prompt 選擇 */}
        <div className="mb-4">
          <div className="flex items-center justify-between mb-1">
            <label className="text-xs text-gray-400">Prompt</label>
            <button onClick={() => setShowPromptMgr(!showPromptMgr)} className="text-xs text-blue-400 hover:text-blue-300">管理</button>
          </div>
          <select value={selectedPrompt.id} onChange={e => setSelectedPrompt(prompts.find(p => p.id === e.target.value)!)}
            className="w-full bg-gray-800 rounded-lg px-3 py-2 text-sm outline-none">
            {prompts.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </div>

        {/* Prompt 管理器 */}
        {showPromptMgr && (
          <div className="mb-4 border border-gray-700 rounded-xl p-3">
            <p className="text-xs text-gray-400 mb-2">新增 Prompt</p>
            <input className="w-full bg-gray-800 rounded-lg px-3 py-2 text-sm mb-2 outline-none"
              placeholder="名稱" value={newPrompt.name} onChange={e => setNewPrompt({...newPrompt, name: e.target.value})} />
            <textarea className="w-full bg-gray-800 rounded-lg px-3 py-2 text-sm mb-2 outline-none resize-none"
              placeholder="Prompt 內容" rows={3} value={newPrompt.content}
              onChange={e => setNewPrompt({...newPrompt, content: e.target.value})} />
            <button onClick={addPrompt} className="w-full bg-blue-600 hover:bg-blue-500 rounded-lg py-1.5 text-sm">新增</button>
            <div className="mt-2 space-y-1">
              {prompts.filter(p => !DEFAULT_PROMPTS.find(d => d.id === p.id)).map(p => (
                <div key={p.id} className="flex items-center justify-between text-xs text-gray-400">
                  <span>{p.name}</span>
                  <button onClick={() => deletePrompt(p.id)} className="text-red-400 hover:text-red-300">刪除</button>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="flex-1" />

        <button onClick={clearChat} className="w-full bg-gray-800 hover:bg-gray-700 rounded-xl py-2 text-sm text-gray-300">
          🗑️ 清除對話
        </button>
        <p className="text-xs text-gray-600 text-center mt-2">v1.0</p>
      </aside>

      {/* 主聊天區 */}
      <div className="flex-1 flex flex-col">
        {/* 訊息列表 */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {messages.length === 0 && (
            <div className="flex items-center justify-center h-full text-gray-600">
              <div className="text-center">
                <div className="text-5xl mb-4">🤖</div>
                <p className="text-lg">開始對話</p>
                <p className="text-sm mt-1">目前使用：{selectedPrompt.name}</p>
              </div>
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div className={`max-w-3xl rounded-2xl px-5 py-3 ${
                m.role === 'user' ? 'bg-blue-600 rounded-tr-sm' : 'bg-gray-800 rounded-tl-sm'
              }`}>
                {m.role === 'assistant' ? (
                  <div
                    className="prose prose-invert prose-sm max-w-none"
                    dangerouslySetInnerHTML={{ __html: marked(m.content || '▊') as string }}
                  />
                ) : (
                  <p className="whitespace-pre-wrap">{m.content}</p>
                )}
              </div>
            </div>
          ))}
          <div ref={bottomRef} />
        </div>

        {/* 輸入區 */}
        {error && <p className="text-red-400 text-xs px-6">{error}</p>}
        <div className="p-4 border-t border-gray-800">
          <div className="flex gap-3 items-end">
            <textarea
              ref={textareaRef}
              className="flex-1 bg-gray-800 rounded-2xl px-4 py-3 outline-none focus:ring-2 focus:ring-blue-500 resize-none text-sm"
              placeholder="輸入訊息... (Enter 發送，Shift+Enter 換行)"
              value={input}
              onChange={e => { setInput(e.target.value); e.target.style.height = 'auto'; e.target.style.height = Math.min(e.target.scrollHeight, 200) + 'px' }}
              onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage() } }}
              rows={1}
              style={{ minHeight: '44px', maxHeight: '200px' }}
            />
            <button onClick={sendMessage} disabled={streaming || !input.trim()}
              className="bg-blue-600 hover:bg-blue-500 disabled:opacity-40 rounded-2xl w-11 h-11 flex items-center justify-center text-lg transition-all active:scale-95">
              {streaming ? '⏳' : '↑'}
            </button>
          </div>
        </div>
      </div>
    </main>
  )
}
