import React, { useState } from 'react'
import { Check, Copy, Database, BookOpen, GitCompare } from 'lucide-react'
import StatsTable from './StatsTable'
import StatsChart from './StatsChart'

function F1LogoAvatar() {
  return (
    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#e10600] text-white shadow-md shadow-[#e10600]/25">
      <svg viewBox="0 0 32 16" className="h-4 w-5 fill-current" aria-hidden="true">
        <path d="M2 14L7.5 3H21l-1.5 3H10L8.2 9.5h8.2L15 12.5H6.8L6 14H2zm19.5 0L27 3h3l-5.5 11h-3z" />
      </svg>
    </div>
  )
}

function renderInlineFormatting(text) {
  // Handle **bold** and `code` inline
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g)
  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return (
        <strong key={idx} className="font-semibold text-white">
          {part.slice(2, -2)}
        </strong>
      )
    }
    if (part.startsWith('`') && part.endsWith('`')) {
      return (
        <code
          key={idx}
          className="rounded bg-zinc-800 px-1.5 py-0.5 font-mono text-xs text-[#ff6b66]"
        >
          {part.slice(1, -1)}
        </code>
      )
    }
    return part
  })
}

function SimpleMarkdown({ content }) {
  if (!content) return null
  const lines = content.split('\n')

  return (
    <div className="space-y-1.5 text-sm leading-relaxed text-zinc-200">
      {lines.map((line, i) => {
        const trimmed = line.trim()
        if (!trimmed) return <div key={i} className="h-1" />

        if (trimmed.startsWith('### ')) {
          return (
            <h4 key={i} className="pt-1 text-sm font-bold text-white">
              {renderInlineFormatting(trimmed.slice(4))}
            </h4>
          )
        }
        if (trimmed.startsWith('## ')) {
          return (
            <h3 key={i} className="pt-1 text-base font-bold text-white">
              {renderInlineFormatting(trimmed.slice(3))}
            </h3>
          )
        }
        if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
          return (
            <div key={i} className="flex items-start gap-2 pl-1">
              <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-[#e10600]" />
              <span>{renderInlineFormatting(trimmed.slice(2))}</span>
            </div>
          )
        }
        if (/^\d+\.\s/.test(trimmed)) {
          const dotIdx = trimmed.indexOf('.')
          const num = trimmed.slice(0, dotIdx + 1)
          const rest = trimmed.slice(dotIdx + 2)
          return (
            <div key={i} className="flex items-start gap-2 pl-1">
              <span className="font-mono text-xs font-bold text-[#ff4d47] pt-0.5">{num}</span>
              <span>{renderInlineFormatting(rest)}</span>
            </div>
          )
        }
        return <p key={i}>{renderInlineFormatting(trimmed)}</p>
      })}
    </div>
  )
}

function TypeBadge({ type }) {
  if (!type) return null
  const config = {
    STATS: { icon: Database, label: 'FastF1 Stats', cls: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/30' },
    KNOWLEDGE: { icon: BookOpen, label: 'F1 Knowledge', cls: 'text-sky-400 bg-sky-500/10 border-sky-500/30' },
    COMPARISON: { icon: GitCompare, label: 'Comparison', cls: 'text-amber-300 bg-amber-500/10 border-amber-500/30' },
  }[type]

  if (!config) return null
  const Icon = config.icon

  return (
    <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${config.cls}`}>
      <Icon className="h-3 w-3" />
      {config.label}
    </span>
  )
}

export default function ChatMessage({ message }) {
  const [copied, setCopied] = useState(false)
  const isUser = message.role === 'user'

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message.content || '')
      setCopied(true)
      setTimeout(() => setCopied(false), 1800)
    } catch {
      // Ignore clipboard errors in restricted contexts
    }
  }

  if (isUser) {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] sm:max-w-[75%] rounded-2xl rounded-tr-sm border border-[#e10600]/40 bg-gradient-to-br from-[#e10600]/20 to-zinc-900 px-4 py-3 text-sm text-white shadow-md">
          <p className="whitespace-pre-wrap leading-relaxed">{message.content}</p>
        </div>
      </div>
    )
  }

  return (
    <div className="flex items-start gap-3">
      <F1LogoAvatar />

      <div className="min-w-0 flex-1 space-y-2">
        <div className="rounded-2xl rounded-tl-sm border border-zinc-800/90 bg-[#121217] px-4 py-3.5 shadow-lg">
          {/* Header row: badge + copy button */}
          <div className="mb-2 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="text-xs font-bold tracking-wide text-zinc-300">F1 Analyst</span>
              <TypeBadge type={message.question_type} />
            </div>

            <button
              type="button"
              onClick={handleCopy}
              title="Copy answer"
              className="inline-flex items-center gap-1 rounded-lg border border-zinc-800 bg-zinc-900 px-2 py-1 text-[11px] text-zinc-400 transition hover:border-zinc-700 hover:text-white cursor-pointer"
            >
              {copied ? (
                <>
                  <Check className="h-3 w-3 text-emerald-400" />
                  <span className="text-emerald-400">Copied</span>
                </>
              ) : (
                <>
                  <Copy className="h-3 w-3" />
                  <span>Copy</span>
                </>
              )}
            </button>
          </div>

          {/* Answer Text */}
          <SimpleMarkdown content={message.content} />

          {/* Pit Wall KPI Highlights Strip */}
          {message.highlights && message.highlights.length > 0 && (
            <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
              {message.highlights.map((item, idx) => (
                <div
                  key={idx}
                  className="rounded-lg border border-zinc-800/90 bg-zinc-950/70 px-3 py-2"
                >
                  <div className="text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
                    {item.label}
                  </div>
                  <div className="mt-0.5 truncate font-mono text-xs font-semibold text-zinc-100" title={item.value}>
                    {item.value}
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Data Table & Chart */}
          {message.table_data && <StatsTable tableData={message.table_data} />}
          {message.chart_data && <StatsChart chartData={message.chart_data} />}

          {/* Sources footer */}
          {message.sources && message.sources.length > 0 && (
            <div className="mt-3 flex flex-wrap items-center gap-1.5 border-t border-zinc-800/80 pt-2.5 text-[11px] text-zinc-400">
              <span className="font-semibold text-zinc-300">Source:</span>
              <span>{message.sources.join(' + ')}</span>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
