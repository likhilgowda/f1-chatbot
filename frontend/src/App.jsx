import React, { useEffect, useRef, useState } from 'react'
import { Menu, Sparkles, Gauge } from 'lucide-react'
import ChatSidebar from './components/ChatSidebar'
import ChatMessage from './components/ChatMessage'
import ChatInput from './components/ChatInput'

const SUGGESTED_QUESTIONS = [
  'Who were the 5 fastest drivers in Austrian GP Q 2023?',
  'Explain DRS in simple words',
  'Compare Verstappen vs Lewis Hamilton in 2023',
  'Who won the 2023 Austrian GP and what was the strategy?',
  'What tires did each driver use in the race?',
]

const API_BASE = import.meta.env.VITE_API_URL || ''

export default function App() {
  const [chats, setChats] = useState([])
  const [activeChatId, setActiveChatId] = useState(null)
  const [messages, setMessages] = useState([])
  const [isLoading, setIsLoading] = useState(false)
  const [selectedYear, setSelectedYear] = useState(2023)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [errorBanner, setErrorBanner] = useState(null)

  const messagesEndRef = useRef(null)

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages, isLoading])

  const fetchChats = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/chats`)
      if (!res.ok) return
      const data = await res.json()
      setChats(data.chats || [])
    } catch {
      // Backend may still be starting
    }
  }

  useEffect(() => {
    fetchChats()
  }, [])

  const handleSelectChat = async (chatId) => {
    setErrorBanner(null)
    setActiveChatId(chatId)
    try {
      const res = await fetch(`${API_BASE}/api/chat/${chatId}`)
      if (!res.ok) throw new Error('Could not load chat history')
      const data = await res.json()
      setMessages(data.messages || [])
    } catch (err) {
      setErrorBanner(err.message)
    }
  }

  const handleNewChat = async () => {
    setErrorBanner(null)
    try {
      const res = await fetch(`${API_BASE}/api/chat/new`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: 'New F1 Chat' }),
      })
      if (!res.ok) throw new Error('Failed to create new chat')
      const newChat = await res.json()
      setActiveChatId(newChat.chat_id)
      setMessages([])
      await fetchChats()
    } catch (err) {
      // Fallback to local fresh state if backend unreachable
      setActiveChatId(null)
      setMessages([])
      setErrorBanner(err.message)
    }
  }

  const handleDeleteChat = async (chatId) => {
    setErrorBanner(null)
    try {
      const res = await fetch(`${API_BASE}/api/chat/${chatId}`, {
        method: 'DELETE',
      })
      if (!res.ok) throw new Error('Failed to delete chat')
      if (activeChatId === chatId) {
        setActiveChatId(null)
        setMessages([])
      }
      await fetchChats()
    } catch (err) {
      setErrorBanner(err.message)
    }
  }

  const handleSend = async (text) => {
    if (!text.trim() || isLoading) return
    setErrorBanner(null)

    const optimisticUserMsg = {
      id: `local-${Date.now()}`,
      role: 'user',
      content: text,
    }
    setMessages((prev) => [...prev, optimisticUserMsg])
    setIsLoading(true)

    try {
      const res = await fetch(`${API_BASE}/api/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: text,
          chat_id: activeChatId,
          year: selectedYear,
        }),
      })

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}))
        throw new Error(errData.detail || `Request failed (${res.status})`)
      }

      const data = await res.json()
      if (data.chat_id && data.chat_id !== activeChatId) {
        setActiveChatId(data.chat_id)
      }

      const botMsg = {
        id: `bot-${Date.now()}`,
        role: 'assistant',
        content: data.answer_text,
        table_data: data.table_data,
        chart_data: data.chart_data,
        highlights: data.highlights || [],
        sources: data.sources,
        question_type: data.question_type,
      }

      setMessages((prev) => [...prev, botMsg])
      await fetchChats()
    } catch (err) {
      setErrorBanner(err.message || 'Unable to reach F1 backend server.')
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: 'assistant',
          content: "I couldn't reach the F1 backend server. Please verify the FastAPI backend is running on port 8000.",
          sources: ['System'],
          question_type: 'KNOWLEDGE',
        },
      ])
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div className="flex h-screen w-full overflow-hidden bg-[#09090b] text-zinc-100">
      <ChatSidebar
        chats={chats}
        activeChatId={activeChatId}
        onSelectChat={handleSelectChat}
        onNewChat={handleNewChat}
        onDeleteChat={handleDeleteChat}
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Header */}
        <header className="flex items-center justify-between border-b border-zinc-800/80 bg-[#0d0d10]/90 px-4 py-3 backdrop-blur-sm">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="rounded-lg border border-zinc-800 bg-zinc-900 p-2 text-zinc-300 hover:text-white lg:hidden"
              aria-label="Open menu"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="flex items-center gap-2">
              <span className="h-2.5 w-2.5 rounded-full bg-[#e10600] shadow-sm shadow-[#e10600]" />
              <h1 className="text-sm sm:text-base font-bold tracking-tight text-white">
                F1 Knowledge Chatbot
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <select
              value={selectedYear}
              onChange={(e) => setSelectedYear(Number(e.target.value))}
              disabled={isLoading}
              className="rounded-lg border border-zinc-800 bg-zinc-900 px-2 py-1 text-xs font-semibold text-zinc-300 sm:hidden"
              aria-label="Season Year"
            >
              {[2024, 2023, 2022, 2021, 2020, 2019, 2018].map((yr) => (
                <option key={yr} value={yr}>
                  {yr}
                </option>
              ))}
            </select>
            <span className="hidden sm:inline-flex items-center gap-1.5 rounded-full border border-zinc-800 bg-zinc-900/80 px-3 py-1 text-xs text-zinc-400">
              <Gauge className="h-3.5 w-3.5 text-[#e10600]" />
              Real FastF1 Telemetry
            </span>
          </div>
        </header>

        {/* Error Banner */}
        {errorBanner && (
          <div className="border-b border-red-500/30 bg-red-950/40 px-4 py-2 text-xs text-red-300">
            {errorBanner}
          </div>
        )}

        {/* Chat Stream */}
        <main className="flex-1 overflow-y-auto px-3 py-6 sm:px-6">
          <div className="mx-auto max-w-4xl">
            {messages.length === 0 ? (
              <div className="flex min-h-[60vh] flex-col items-center justify-center text-center">
                <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-[#e10600] text-white shadow-xl shadow-[#e10600]/25">
                  <svg viewBox="0 0 32 16" className="h-7 w-9 fill-current" aria-hidden="true">
                    <path d="M2 14L7.5 3H21l-1.5 3H10L8.2 9.5h8.2L15 12.5H6.8L6 14H2zm19.5 0L27 3h3l-5.5 11h-3z" />
                  </svg>
                </div>
                <h2 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
                  Pit Wall <span className="text-[#e10600]">F1</span> Assistant
                </h2>
                <p className="mt-2 max-w-lg text-sm text-zinc-400">
                  Ask anything about Formula 1 — real qualifying lap times, race tire strategies,
                  driver comparisons, or FIA rules. Zero guesswork.
                </p>

                {/* Suggested Questions Chips */}
                <div className="mt-8 w-full max-w-2xl">
                  <div className="mb-3 flex items-center justify-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-zinc-500">
                    <Sparkles className="h-3.5 w-3.5 text-[#e10600]" />
                    Try asking
                  </div>
                  <div className="flex flex-wrap justify-center gap-2.5">
                    {SUGGESTED_QUESTIONS.map((q) => (
                      <button
                        key={q}
                        type="button"
                        onClick={() => handleSend(q)}
                        className="rounded-xl border border-zinc-800 bg-[#121216] px-3.5 py-2 text-left text-xs sm:text-sm text-zinc-200 transition hover:border-[#e10600]/60 hover:bg-zinc-900 hover:text-white cursor-pointer"
                      >
                        {q}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            ) : (
              <div className="space-y-6">
                {messages.map((msg) => (
                  <ChatMessage key={msg.id} message={msg} />
                ))}

                {/* Loading State */}
                {isLoading && (
                  <div className="flex items-start gap-3">
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#e10600] text-white shadow-md shadow-[#e10600]/25">
                      <svg viewBox="0 0 32 16" className="h-4 w-5 fill-current" aria-hidden="true">
                        <path d="M2 14L7.5 3H21l-1.5 3H10L8.2 9.5h8.2L15 12.5H6.8L6 14H2zm19.5 0L27 3h3l-5.5 11h-3z" />
                      </svg>
                    </div>
                    <div className="rounded-2xl rounded-tl-sm border border-zinc-800 bg-[#121217] px-4 py-3 shadow-lg">
                      <div className="flex items-center gap-3 text-sm text-zinc-300">
                        <span className="font-medium">Fetching real F1 data...</span>
                        <span className="flex items-center gap-1">
                          <span className="typing-dot h-1.5 w-1.5 rounded-full bg-[#e10600]" />
                          <span className="typing-dot h-1.5 w-1.5 rounded-full bg-[#e10600]" />
                          <span className="typing-dot h-1.5 w-1.5 rounded-full bg-[#e10600]" />
                        </span>
                      </div>
                    </div>
                  </div>
                )}

                <div ref={messagesEndRef} />
              </div>
            )}
          </div>
        </main>

        <ChatInput
          onSend={handleSend}
          disabled={isLoading}
          selectedYear={selectedYear}
          onYearChange={setSelectedYear}
        />
      </div>
    </div>
  )
}
