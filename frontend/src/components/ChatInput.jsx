import React, { useRef, useState } from 'react'
import { SendHorizontal } from 'lucide-react'

export default function ChatInput({ onSend, disabled, selectedYear, onYearChange }) {
  const [text, setText] = useState('')
  const textareaRef = useRef(null)

  const submit = () => {
    const trimmed = text.trim()
    if (!trimmed || disabled) return
    onSend(trimmed)
    setText('')
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      submit()
    }
  }

  const handleChange = (e) => {
    setText(e.target.value)
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 140)}px`
    }
  }

  return (
    <div className="border-t border-zinc-800/80 bg-[#09090b]/95 px-3 py-3 sm:px-6 sm:py-4">
      <div className="mx-auto max-w-4xl">
        <div className="flex items-end gap-2 rounded-2xl border border-zinc-800 bg-[#121216] p-2 shadow-xl focus-within:border-[#e10600]/60 transition-colors">
          <div className="hidden sm:flex items-center pl-1 pb-1">
            <select
              value={selectedYear}
              onChange={(e) => onYearChange(Number(e.target.value))}
              disabled={disabled}
              title="Default F1 season year when not specified in question"
              className="rounded-lg border border-zinc-700/80 bg-zinc-900 px-2 py-1.5 text-xs font-semibold text-zinc-300 outline-none focus:border-[#e10600]"
            >
              {[2024, 2023, 2022, 2021, 2020, 2019, 2018].map((yr) => (
                <option key={yr} value={yr}>
                  {yr}
                </option>
              ))}
            </select>
          </div>

          <textarea
            ref={textareaRef}
            rows={1}
            value={text}
            onChange={handleChange}
            onKeyDown={handleKeyDown}
            disabled={disabled}
            placeholder="Ask about F1 lap times, race strategy, DRS rules, or driver comparisons..."
            className="max-h-36 flex-1 resize-none bg-transparent px-2 py-1.5 text-sm text-zinc-100 placeholder-zinc-500 outline-none disabled:opacity-50"
          />

          <button
            type="button"
            onClick={submit}
            disabled={disabled || !text.trim()}
            aria-label="Send message"
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#e10600] text-white transition hover:bg-[#c80500] disabled:cursor-not-allowed disabled:bg-zinc-800 disabled:text-zinc-500 cursor-pointer"
          >
            <SendHorizontal className="h-4 w-4" />
          </button>
        </div>
        <div className="mt-1.5 flex items-center justify-between px-2 text-[11px] text-zinc-500">
          <span>Enter to send · Shift+Enter for new line</span>
          <span>Answers strictly from FastF1 & FIA F1 Knowledge Base</span>
        </div>
      </div>
    </div>
  )
}
