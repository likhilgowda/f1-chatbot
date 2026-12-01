import React from 'react'

function renderCellContent(col, val) {
  if (val === null || val === undefined || val === '') return '-'
  const str = String(val)

  // Highlight Pole / Fastest gap badges
  if (col === 'Gap' && (str === 'Pole' || str === 'Fastest')) {
    return (
      <span className="inline-flex items-center rounded-full bg-[#e10600]/20 px-2 py-0.5 text-xs font-semibold text-[#ff4d47] border border-[#e10600]/40">
        {str}
      </span>
    )
  }

  // Colorize tire compound mentions inside Strategy or Color/Compound columns
  if (col === 'Strategy' || col === 'Compound' || col === 'Color') {
    const parts = str.split(' -> ')
    if (parts.length > 1 || col === 'Compound' || col === 'Color') {
      return (
        <div className="flex flex-wrap items-center gap-1.5">
          {parts.map((part, idx) => {
            const lower = part.toLowerCase()
            let badgeStyle = 'bg-zinc-800 text-zinc-200 border-zinc-700'
            if (lower.includes('soft') || lower === 'red') {
              badgeStyle = 'bg-red-500/15 text-red-400 border-red-500/40'
            } else if (lower.includes('medium') || lower === 'yellow') {
              badgeStyle = 'bg-amber-400/15 text-amber-300 border-amber-400/40'
            } else if (lower.includes('hard') || lower === 'white') {
              badgeStyle = 'bg-zinc-100/15 text-zinc-100 border-zinc-400/40'
            } else if (lower.includes('inter') || lower === 'green') {
              badgeStyle = 'bg-emerald-500/15 text-emerald-400 border-emerald-500/40'
            } else if (lower.includes('wet') || lower === 'blue') {
              badgeStyle = 'bg-sky-500/15 text-sky-400 border-sky-500/40'
            }
            return (
              <React.Fragment key={idx}>
                <span className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium ${badgeStyle}`}>
                  {part}
                </span>
                {idx < parts.length - 1 && <span className="text-zinc-500 text-xs">→</span>}
              </React.Fragment>
            )
          })}
        </div>
      )
    }
  }

  if (col === 'Position' || col === 'Pos') {
    if (str === '1' || str === 'P1') {
      return (
        <span className="inline-flex h-6 w-6 items-center justify-center rounded-md bg-[#e10600] text-xs font-bold text-white">
          {str}
        </span>
      )
    }
    if (str === '2' || str === 'P2') {
      return (
        <span className="inline-flex h-6 w-6 items-center justify-center rounded-md bg-zinc-300/20 text-xs font-bold text-zinc-200 border border-zinc-400/40">
          {str}
        </span>
      )
    }
    if (str === '3' || str === 'P3') {
      return (
        <span className="inline-flex h-6 w-6 items-center justify-center rounded-md bg-amber-600/25 text-xs font-bold text-amber-300 border border-amber-500/40">
          {str}
        </span>
      )
    }
  }

  return str
}

export default function StatsTable({ tableData }) {
  if (!tableData || !tableData.rows || tableData.rows.length === 0) return null

  const { title, columns, rows } = tableData

  return (
    <div className="mt-3 overflow-hidden rounded-xl border border-zinc-800 bg-[#111115] shadow-lg">
      {title && (
        <div className="flex items-center justify-between border-b border-zinc-800 bg-zinc-900/70 px-4 py-2.5">
          <div className="flex items-center gap-2">
            <span className="h-2 w-2 rounded-full bg-[#e10600]" />
            <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-200">
              {title}
            </h4>
          </div>
          <span className="text-[11px] text-zinc-500">{rows.length} rows</span>
        </div>
      )}
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-zinc-800/80 bg-zinc-950/60 text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
              {columns.map((col) => (
                <th key={col} className="whitespace-nowrap px-4 py-2.5">
                  {col}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-800/60">
            {rows.map((row, idx) => (
              <tr
                key={idx}
                className="transition-colors hover:bg-zinc-900/60"
              >
                {columns.map((col) => (
                  <td
                    key={col}
                    className={`whitespace-nowrap px-4 py-2.5 text-xs sm:text-sm ${
                      col.includes('Time') || col === 'Gap' || col.includes('Pace')
                        ? 'font-mono text-zinc-100'
                        : 'text-zinc-200'
                    }`}
                  >
                    {renderCellContent(col, row[col])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
