import { useEffect, useMemo, useState } from "react"
import { AlertCircle, Inbox, LoaderCircle } from "lucide-react"
import { CartesianGrid, ComposedChart, Legend, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"

import { Panel } from "@/components/shared/common"
import { fetchInterest, type InterestResponse } from "@/services/quan-tam"

type Signal = "trends" | "wiki"

const GRID = "hsl(var(--border))"
const TICK = { fontSize: 10, fill: "hsl(var(--muted-foreground))" }
const SI_COLOR = "#6366f1"
const SIGNAL_META: Record<Signal, { label: string; color: string; axis: string }> = {
  trends: { label: "Google Trends (thang chung)", color: "#f59e0b", axis: "Chỉ số Trends" },
  wiki: { label: "Lượt xem Wikipedia", color: "#0ea5e9", axis: "Lượt xem" },
}

interface Row {
  month: string
  si: number | null
  signal: number | null
}

/**
 * Mức quan tâm (Google Trends, Wikipedia) đặt cạnh Sentiment Index theo tháng (X6).
 * Hai trục: trái là Sentiment Index, phải là mức quan tâm. Mức quan tâm thể hiện sự chú ý, không phải cảm xúc.
 */
export default function QuanTamPanel({ platform, months = 36 }: { platform: string; months?: number }) {
  const [data, setData] = useState<InterestResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [signal, setSignal] = useState<Signal>("trends")

  useEffect(() => {
    if (!platform) return
    let alive = true
    setLoading(true)
    setError(null)
    fetchInterest(platform, months)
      .then((res) => {
        if (!alive) return
        setData(res)
        // Nền tảng không có Wikipedia thì quay về Trends, tránh để người dùng nhìn biểu đồ trống.
        setSignal((current) => (current === "wiki" && !res.wiki_available ? "trends" : current))
      })
      .catch((err: unknown) => {
        if (!alive) return
        setData(null)
        setError(err instanceof Error ? err.message : "Không tải được mức quan tâm từ API")
      })
      .finally(() => alive && setLoading(false))
    return () => {
      alive = false
    }
  }, [platform, months])

  const { rows, partialMonth } = useMemo(() => {
    if (!data) return { rows: [] as Row[], partialMonth: null as string | null }
    let partial: string | null = null
    const mapped = data.data.map((p) => {
      const month = p.month.slice(0, 7)
      let value = signal === "trends" ? p.trends : p.wiki_views
      // Tháng Trends dở dang chưa đủ tháng: không vẽ để khỏi tạo cảm giác "tụt mạnh".
      if (signal === "trends" && p.trends_is_partial) {
        partial = month
        value = null
      }
      return { month, si: p.sentiment_index, signal: value }
    })
    return { rows: mapped, partialMonth: partial }
  }, [data, signal])

  const hasSignal = rows.some((r) => r.signal !== null)
  const hasSi = rows.some((r) => r.si !== null)
  const meta = SIGNAL_META[signal]
  const signalAvailable = data ? (signal === "trends" ? data.trends_available : data.wiki_available) : false

  if (!platform) return null

  return (
    <Panel
      title="Mức quan tâm và cảm xúc"
      subtitle="Google Trends, Wikipedia đặt cạnh Sentiment Index theo tháng · nguồn /api/v1/interest"
      className="mt-4"
    >
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <span className="text-[10px] font-medium text-muted-foreground">Nguồn quan tâm</span>
        <div className="flex rounded-lg border border-border p-0.5">
          {(["trends", "wiki"] as const).map((key) => {
            const disabled = key === "wiki" && !!data && !data.wiki_available
            return (
              <button
                key={key}
                type="button"
                disabled={disabled}
                title={disabled ? data?.wiki_message ?? undefined : undefined}
                onClick={() => setSignal(key)}
                className={`rounded-md px-3 py-2 text-xs font-medium disabled:cursor-not-allowed disabled:opacity-40 ${
                  signal === key ? "bg-indigo-600 text-white" : "text-muted-foreground"
                }`}
              >
                {key === "trends" ? "Google Trends" : "Wikipedia"}
              </button>
            )
          })}
        </div>
      </div>

      {loading && (
        <div role="status" className="flex h-[280px] items-center justify-center gap-2 text-xs text-muted-foreground">
          <LoaderCircle className="size-5 animate-spin text-indigo-600" /> Đang tải mức quan tâm của {platform}...
        </div>
      )}

      {!loading && error && (
        <div role="alert" className="flex items-start gap-2 rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-xs text-destructive">
          <AlertCircle className="mt-0.5 size-4 shrink-0" /> {error}
        </div>
      )}

      {!loading && !error && data && (!signalAvailable || !hasSignal) && (
        <div className="flex h-[200px] flex-col items-center justify-center gap-1 rounded-xl border border-dashed border-border text-center text-xs text-muted-foreground">
          <Inbox className="size-6" />
          {signal === "wiki" ? (data.wiki_message ?? "Chưa có dữ liệu Wikipedia.") : "Chưa có dữ liệu Google Trends cho nền tảng này."}
        </div>
      )}

      {!loading && !error && data && signalAvailable && hasSignal && (
        <>
          <div className="h-[300px]" role="img" aria-label={`Biểu đồ hai trục: Sentiment Index và ${meta.label} của ${data.platform}`}>
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={rows} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid stroke={GRID} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="month" tick={TICK} tickLine={false} axisLine={false} minTickGap={24} />
                <YAxis yAxisId="si" tick={TICK} tickLine={false} axisLine={false} width={40} domain={[-100, 100]} />
                <YAxis yAxisId="signal" orientation="right" tick={TICK} tickLine={false} axisLine={false} width={48} />
                <ReferenceLine yAxisId="si" y={0} stroke={GRID} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line yAxisId="si" type="monotone" dataKey="si" name="Sentiment Index" stroke={SI_COLOR} strokeWidth={2} dot={false} connectNulls={false} isAnimationActive={false} />
                <Line yAxisId="signal" type="monotone" dataKey="signal" name={meta.label} stroke={meta.color} strokeWidth={2} dot={false} connectNulls={false} isAnimationActive={false} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
          <ul className="mt-3 space-y-1 text-[10px] text-muted-foreground">
            <li>Trục trái: Sentiment Index (−100 đến 100). Trục phải: {meta.axis}.</li>
            {signal === "trends" && <li>{data.trends_note}</li>}
            {signal === "trends" && Math.max(...rows.map((r) => r.signal ?? 0)) < 10 && (
              <li>
                Mức quan tâm của {data.platform} rất nhỏ so với nền tảng mốc nên đường Trends gần như phẳng; đây là hạn chế của thang chung,
                không có nghĩa là không đổi.
              </li>
            )}
            {partialMonth && <li>Tháng {partialMonth} chưa đủ tháng nên chưa vẽ mức Trends.</li>}
            {!hasSi && <li>Chưa tháng nào đủ 30 đánh giá để tính Sentiment Index trong khoảng này.</li>}
            <li>Mức quan tâm cho biết sự chú ý, không cho biết khen hay chê; tương quan với số đánh giá được phân tích riêng ở báo cáo E3.</li>
          </ul>
        </>
      )}
    </Panel>
  )
}
