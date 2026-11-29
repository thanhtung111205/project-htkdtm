import { useEffect, useState } from "react"
import { Activity, AlertTriangle, Loader2, Sparkles } from "lucide-react"

import { Panel, toneClass } from "@/components/shared/common"
import { fetchInsights, type Insight } from "@/services/mo-rong"

const TONE: Record<Insight["severity"], string> = {
  critical: toneClass.negative,
  warning: toneClass.neutral,
  info: toneClass.info,
}
const LABEL: Record<Insight["severity"], string> = { critical: "Khẩn", warning: "Cần xử lý", info: "Theo dõi" }
const ORDER: Record<Insight["severity"], number> = { critical: 0, warning: 1, info: 2 }

/** Mục khuyến nghị hành động từ số liệu thật (GET /api/v1/insights, G15). */
export function InsightsPanel({ limit = 4 }: { limit?: number }) {
  const [items, setItems] = useState<Insight[] | null>(null)
  const [month, setMonth] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetchInsights()
      .then((r) => {
        setItems([...r.data].sort((a, b) => ORDER[a.severity] - ORDER[b.severity]))
        setMonth(r.month)
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Không tải được khuyến nghị"))
  }, [])

  return (
    <Panel
      title="Khuyến nghị hành động"
      subtitle={month ? `Từ số liệu thật đến tháng ${month.slice(5, 7)}/${month.slice(0, 4)}` : "Từ số liệu thật trong kho"}
      action={<span className="rounded-full bg-emerald-500/10 px-2 py-1 text-[10px] font-semibold text-emerald-600">Dữ liệu thật</span>}
    >
      {error && <p role="alert" className="text-xs text-destructive">{error}</p>}
      {!items && !error && <Loader2 className="mx-auto size-5 animate-spin text-muted-foreground" />}
      {items && items.length === 0 && <p className="text-xs text-muted-foreground">Chưa đủ dữ liệu để đưa ra khuyến nghị.</p>}
      {items && items.length > 0 && (
        <div className="flex flex-col gap-3">
          {items.slice(0, limit).map((item) => (
            <div key={item.key} className="flex gap-3 rounded-xl border border-border p-3">
              <div className={`grid size-8 shrink-0 place-items-center rounded-lg ${TONE[item.severity]}`}>
                {item.severity === "critical" ? <AlertTriangle size={15} /> : item.severity === "warning" ? <Activity size={15} /> : <Sparkles size={15} />}
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex items-start justify-between gap-2">
                  <p className="text-xs font-semibold leading-5 text-foreground">{item.title}</p>
                  <span className={`shrink-0 rounded-full px-2 py-0.5 text-[9px] font-semibold ${TONE[item.severity]}`}>{LABEL[item.severity]}</span>
                </div>
                <p className="mt-1 text-[10px] leading-relaxed text-muted-foreground">{item.finding}</p>
                <p className="mt-1 text-[10px] leading-relaxed text-foreground/80">
                  <b>Hành động:</b> {item.action} <span className="text-muted-foreground">({item.department})</span>
                </p>
              </div>
            </div>
          ))}
        </div>
      )}
    </Panel>
  )
}
