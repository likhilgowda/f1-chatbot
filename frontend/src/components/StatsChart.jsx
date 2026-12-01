import React from 'react'
import { BarChart3 } from 'lucide-react'

function getTeamBarStyle(team, isBest) {
  if (team) {
    const t = team.toLowerCase()
    if (t.includes('red bull')) return 'bg-gradient-to-r from-[#1e41ff] to-[#3671C6]'
    if (t.includes('ferrari')) return 'bg-gradient-to-r from-[#b80018] to-[#E80020]'
    if (t.includes('mercedes')) return 'bg-gradient-to-r from-[#00a19c] to-[#27F4D2]'
    if (t.includes('mclaren')) return 'bg-gradient-to-r from-[#d46200] to-[#FF8000]'
    if (t.includes('aston martin')) return 'bg-gradient-to-r from-[#176b50] to-[#229971]'
    if (t.includes('alpine')) return 'bg-gradient-to-r from-[#006bb6] to-[#FF87BC]'
    if (t.includes('williams')) return 'bg-gradient-to-r from-[#1e4b8f] to-[#64C4FF]'
    if (t.includes('haas')) return 'bg-gradient-to-r from-zinc-500 to-zinc-300'
    if (t.includes('sauber') || t.includes('alfa')) return 'bg-gradient-to-r from-[#00a651] to-[#52E252]'
    if (t.includes('alphatauri') || t.includes('rb')) return 'bg-gradient-to-r from-[#3a5bbf] to-[#6692FF]'
  }
  return isBest
    ? 'bg-gradient-to-r from-[#e10600] to-[#ff3b30]'
    : 'bg-gradient-to-r from-zinc-600 to-zinc-500'
}

export default function StatsChart({ chartData }) {
  if (!chartData || !chartData.items || chartData.items.length === 0) return null

  const { title, items, lower_is_better } = chartData
  const values = items.map((i) => Number(i.value)).filter((v) => !Number.isNaN(v))
  if (values.length === 0) return null

  const minVal = Math.min(...values)
  const maxVal = Math.max(...values)

  const getWidthPercent = (val) => {
    if (maxVal === minVal) return 85
    if (lower_is_better) {
      const spread = maxVal - minVal
      const base = Math.max(0, minVal - spread * 0.6)
      const normalized = ((val - base) / (maxVal - base)) * 100
      return Math.max(20, Math.min(100, normalized))
    }
    return Math.max(8, (val / maxVal) * 100)
  }

  return (
    <div className="mt-3 rounded-xl border border-zinc-800 bg-[#111115] p-4 shadow-lg">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <BarChart3 className="h-4 w-4 text-[#e10600]" />
          <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-200">
            {title || 'Telemetry & Stats Comparison'}
          </h4>
        </div>
        {lower_is_better && (
          <span className="text-[11px] text-zinc-500">Lower = Faster</span>
        )}
      </div>

      <div className="space-y-2.5">
        {items.map((item, idx) => {
          const val = Number(item.value)
          const pct = getWidthPercent(val)
          const isBest = lower_is_better ? val === minVal : val === maxVal
          const barCls = getTeamBarStyle(item.team, isBest)

          return (
            <div key={`${item.label}-${idx}`} className="flex items-center gap-3">
              <div className="w-20 shrink-0 truncate text-xs font-semibold text-zinc-200" title={item.team || item.label}>
                {item.label}
              </div>
              <div className="relative h-5 flex-1 overflow-hidden rounded-md bg-zinc-900 border border-zinc-800/80">
                <div
                  className={`h-full rounded-md transition-all duration-500 ${barCls}`}
                  style={{ width: `${pct}%` }}
                />
              </div>
              <div className="w-28 shrink-0 text-right font-mono text-xs text-zinc-200">
                {item.display ?? item.value}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
