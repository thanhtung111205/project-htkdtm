import { useEffect, useMemo, useState } from "react"
import { Link } from "react-router-dom"
import { Activity, AlertTriangle, Loader2, Sparkles } from "lucide-react"
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"

import { KpiCard, PageHeading, Panel, formatNumber, toneClass } from "@/components/shared/common"
import { fetchKpi, fetchNewsSummary, fetchReviews, type KpiPeriod, type NewsSummary } from "@/services/api"
import { recommendations } from "@/services/mock-data"

const GRID = "hsl(var(--border))"
const TICK = { fontSize: 10, fill: "hsl(var(--muted-foreground))" }
const SOURCE_COLORS = ["#6366f1", "#818cf8", "#a5b4fc", "#c7d2fe"]
const SOURCES = ["Google Play", "App Store", "YouTube"] as const
/** Nền tảng có ít hơn ngưỡng này đánh giá trong tháng thì không xếp hạng (cùng quy ước với chatbot). */
const MIN_REVIEWS_RANK = 30
const TREND_MONTHS = 12
const SPARK_MONTHS = 8

const fmt1 = (v: number) => v.toLocaleString("vi-VN", { minimumFractionDigits: 1, maximumFractionDigits: 1 })
const monthLabel = (iso: string) => `${iso.slice(5, 7)}/${iso.slice(0, 4)}`

/** Gộp các nền tảng của một tháng thành một dòng, trọng số theo số đánh giá. */
interface MonthAgg {
  month: string
  n: number
  pos: number
  neg: number
  si: number
  bhi: number
}

function aggregateByMonth(rows: KpiPeriod[]): MonthAgg[] {
  const map = new Map<string, { n: number; pos: number; neg: number; si: number; bhi: number; nBhi: number }>()
  for (const r of rows) {
    const n = r.new_review_count
    if (!n || r.positive_rate == null || r.negative_rate == null || r.sentiment_index == null) continue
    const m = map.get(r.month) ?? { n: 0, pos: 0, neg: 0, si: 0, bhi: 0, nBhi: 0 }
    m.n += n
    m.pos += r.positive_rate * n
    m.neg += r.negative_rate * n
    m.si += r.sentiment_index * n
    if (r.bhi != null) {
      m.bhi += r.bhi * n
      m.nBhi += n
    }
    map.set(r.month, m)
  }
  return [...map.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([month, m]) => ({
      month,
      n: m.n,
      pos: m.pos / m.n,
      neg: m.neg / m.n,
      si: m.si / m.n,
      bhi: m.nBhi ? m.bhi / m.nBhi : 0,
    }))
}

/** Chênh lệch so với tháng trước; higherIsBetter quyết định màu xanh hay đỏ. */
function delta(cur: number, prev: number | undefined, unit: string, higherIsBetter: boolean) {
  if (prev == null) return { change: "chưa có", positive: true }
  const d = cur - prev
  const sign = d > 0 ? "+" : d < 0 ? "−" : ""
  return { change: `${sign}${fmt1(Math.abs(d))} ${unit}`, positive: higherIsBetter ? d >= 0 : d <= 0 }
}

export default function TongQuanPage() {
  const [rows, setRows] = useState<KpiPeriod[]>([])
  const [sources, setSources] = useState<{ name: string; reviews: number }[]>([])
  const [news, setNews] = useState<NewsSummary | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    Promise.all([
      fetchKpi(),
      Promise.all(SOURCES.map((s) => fetchReviews({ source: s, page_size: 1 }).then((r) => ({ name: s, reviews: r.total })))),
    ])
      .then(([kpi, src]) => {
        if (cancelled) return
        setRows(kpi.data)
        setSources(src)
      })
      .catch((e: Error) => !cancelled && setError(e.message))
      .finally(() => !cancelled && setLoading(false))
    // Báo chí là phần phụ: lỗi ở đây không làm hỏng cả trang.
    fetchNewsSummary()
      .then((n) => !cancelled && setNews(n))
      .catch(() => undefined)
    return () => {
      cancelled = true
    }
  }, [])

  const months = useMemo(() => aggregateByMonth(rows), [rows])
  const latest = months.at(-1)
  const prev = months.at(-2)
  const spark = months.slice(-SPARK_MONTHS)
  const totalReviews = rows.reduce((s, r) => s + r.new_review_count, 0)

  const kpis = latest
    ? [
        {
          title: "Tổng lượt đánh giá",
          value: formatNumber(totalReviews),
          unit: "lượt",
          change: `+${formatNumber(latest.n)} tháng này`,
          positive: true,
          data: spark.map((m) => m.n),
          color: "#6366f1",
        },
        {
          title: "Sentiment Index",
          value: fmt1(latest.si),
          unit: "/ ±100",
          ...delta(latest.si, prev?.si, "điểm", true),
          data: spark.map((m) => m.si),
          color: "#10b981",
        },
        {
          title: "Đánh giá tiêu cực",
          value: fmt1(latest.neg * 100),
          unit: "%",
          ...delta(latest.neg * 100, prev ? prev.neg * 100 : undefined, "điểm %", false),
          data: spark.map((m) => m.neg * 100),
          color: "#f59e0b",
        },
        {
          title: "Chỉ số sức khỏe thương hiệu (BHI)",
          value: fmt1(latest.bhi),
          unit: "/ 100",
          ...delta(latest.bhi, prev?.bhi, "điểm", true),
          data: spark.map((m) => m.bhi),
          color: "#8b5cf6",
        },
      ]
    : []

  const trend = months.slice(-TREND_MONTHS).map((m) => ({
    date: monthLabel(m.month),
    positive: Math.round(m.pos * 1000) / 10,
    neutral: Math.round((1 - m.pos - m.neg) * 1000) / 10,
    negative: Math.round(m.neg * 1000) / 10,
  }))

  const latestRows = latest ? rows.filter((r) => r.month === latest.month) : []
  const ranked = latestRows
    .filter((r) => r.new_review_count >= MIN_REVIEWS_RANK && r.bhi != null)
    .sort((a, b) => (b.bhi ?? 0) - (a.bhi ?? 0))
  const topPlatforms = ranked.slice(0, 4)
  const unranked = latestRows.filter((r) => r.new_review_count < MIN_REVIEWS_RANK).map((r) => r.platform_name)
  const sourceTotal = sources.reduce((s, x) => s + x.reviews, 0)
  const priorityTone = [toneClass.negative, toneClass.neutral, toneClass.muted]

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center gap-2 text-sm text-muted-foreground">
        <Loader2 size={16} className="animate-spin" /> Đang tải số liệu từ kho dữ liệu…
      </div>
    )
  }

  if (error || !latest) {
    return (
      <>
        <PageHeading eyebrow="TỔNG QUAN" title="Tổng quan trải nghiệm học viên" description="Theo dõi sức khỏe thương hiệu trên 9 nền tảng học trực tuyến." />
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
          {error ? `Không tải được số liệu: ${error}` : "Kho dữ liệu chưa có KPI. Hãy chạy ETL ở trang Quản trị."}
        </div>
      </>
    )
  }

  return (
    <>
      <div className="mb-6 flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <PageHeading
          eyebrow="TỔNG QUAN"
          title="Tổng quan trải nghiệm học viên"
          description="Theo dõi sức khỏe thương hiệu trên 9 nền tảng học trực tuyến."
        />
        <div className="mb-6 flex items-center gap-2 text-xs text-muted-foreground">
          <span className="rounded-full bg-emerald-500/10 px-2 py-1 text-[10px] font-semibold text-emerald-600">Dữ liệu thật</span>
          <span>Số liệu đến tháng {monthLabel(latest.month)} · so với tháng {prev ? monthLabel(prev.month) : "trước"}</span>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {kpis.map((item) => (
          <KpiCard key={item.title} {...item} />
        ))}
      </div>

      <div className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-[1.7fr_1fr]">
        <Panel
          title="Diễn biến cảm xúc theo thời gian"
          subtitle={`Tỷ trọng cảm xúc theo tháng, gộp 9 nền tảng · ${trend.length} tháng gần nhất`}
        >
          <div className="mb-3 flex gap-4 text-[11px] text-muted-foreground">
            <span><i className="mr-1.5 inline-block size-2 rounded-full bg-indigo-500" />Tích cực</span>
            <span><i className="mr-1.5 inline-block size-2 rounded-full bg-amber-400" />Trung lập</span>
            <span><i className="mr-1.5 inline-block size-2 rounded-full bg-rose-400" />Tiêu cực</span>
          </div>
          <div className="h-[230px]">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={trend} margin={{ left: -20, right: 4, top: 8, bottom: 0 }}>
                <defs>
                  <linearGradient id="posGradient" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#6366f1" stopOpacity={0.18} />
                    <stop offset="100%" stopColor="#6366f1" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 5" vertical={false} stroke={GRID} />
                <XAxis dataKey="date" tickLine={false} axisLine={false} tick={TICK} />
                <YAxis tickLine={false} axisLine={false} tick={TICK} tickFormatter={(v) => `${v}%`} domain={[0, 100]} />
                <Tooltip formatter={(v) => `${fmt1(Number(v))}%`} />
                <Area type="monotone" dataKey="positive" name="Tích cực" stroke="#6366f1" strokeWidth={2.5} fill="url(#posGradient)" />
                <Line type="monotone" dataKey="neutral" name="Trung lập" stroke="#f59e0b" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="negative" name="Tiêu cực" stroke="#fb7185" strokeWidth={2} dot={false} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel title="Lượt đánh giá theo nguồn" subtitle="Số đánh giá trong kho theo nơi thu thập">
          <div className="h-[150px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={sources} layout="vertical" margin={{ left: 0, right: 18, top: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 5" horizontal={false} stroke={GRID} />
                <XAxis type="number" hide />
                <YAxis type="category" dataKey="name" axisLine={false} tickLine={false} tick={{ fontSize: 11, fill: "hsl(var(--muted-foreground))" }} width={83} />
                <Tooltip formatter={(v) => formatNumber(Number(v))} />
                <Bar dataKey="reviews" name="Lượt đánh giá" radius={[0, 6, 6, 0]} barSize={16}>
                  {sources.map((item, index) => (
                    <Cell key={item.name} fill={SOURCE_COLORS[index % SOURCE_COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-3 flex items-center justify-between border-t border-border pt-3 text-xs">
            <span className="text-muted-foreground">Tổng đánh giá</span>
            <b className="text-foreground">{formatNumber(sourceTotal)}</b>
          </div>
          {news && news.total_articles > 0 && (() => {
            const pos = news.platforms.reduce((s, p) => s + p.positive, 0)
            const neu = news.platforms.reduce((s, p) => s + p.neutral, 0)
            const neg = news.platforms.reduce((s, p) => s + p.negative, 0)
            const all = pos + neu + neg || 1
            return (
              <div className="mt-3 border-t border-border pt-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-muted-foreground">Báo chí (Google News)</span>
                  <b className="text-foreground">{formatNumber(news.total_articles)} bài</b>
                </div>
                <div className="mt-2 flex h-2 overflow-hidden rounded-full bg-muted" title="Cảm xúc tiêu đề bài báo do M1 chấm">
                  <div className="bg-indigo-500" style={{ width: `${(pos / all) * 100}%` }} />
                  <div className="bg-amber-400" style={{ width: `${(neu / all) * 100}%` }} />
                  <div className="bg-rose-400" style={{ width: `${(neg / all) * 100}%` }} />
                </div>
                <p className="mt-1.5 text-[10px] text-muted-foreground">
                  Tiêu đề: {pos} tích cực · {neu} trung lập · {neg} tiêu cực (M1 chấm, mang tính tham khảo)
                </p>
              </div>
            )
          })()}
        </Panel>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-[1.45fr_1fr]">
        <Panel
          title="Bảng xếp hạng nổi bật"
          subtitle={`BHI tháng ${monthLabel(latest.month)} · chỉ xếp nền tảng có từ ${MIN_REVIEWS_RANK} đánh giá`}
          action={<Link to="/so-sanh" className="text-xs font-semibold text-indigo-600">Xem tất cả →</Link>}
        >
          <div className="overflow-x-auto">
            <table className="w-full min-w-[500px] text-left text-xs">
              <thead className="text-[10px] uppercase tracking-wider text-muted-foreground">
                <tr>
                  <th className="pb-3 font-medium">Nền tảng</th>
                  <th className="pb-3 font-medium">Số sao TB</th>
                  <th className="pb-3 font-medium">Tích cực</th>
                  <th className="pb-3 font-medium">Đánh giá</th>
                  <th className="pb-3 text-right font-medium">BHI</th>
                </tr>
              </thead>
              <tbody>
                {topPlatforms.map((p, i) => (
                  <tr key={p.platform_name} className="border-t border-border">
                    <td className="py-3 font-semibold text-foreground">
                      <span className="mr-2 text-muted-foreground">0{i + 1}</span>
                      {p.platform_name}
                    </td>
                    <td className="py-3">★ {p.avg_rating != null ? fmt1(p.avg_rating) : "—"}</td>
                    <td className="py-3">
                      <span className="text-emerald-600">{fmt1((p.positive_rate ?? 0) * 100)}%</span>
                    </td>
                    <td className="py-3">{formatNumber(p.new_review_count)}</td>
                    <td className="py-3 text-right">
                      <span className={`rounded-md px-2 py-1 font-semibold ${toneClass.brand}`}>{fmt1(p.bhi ?? 0)}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {unranked.length > 0 && (
            <p className="mt-3 text-[11px] text-muted-foreground">
              Chưa xếp hạng vì dưới {MIN_REVIEWS_RANK} đánh giá trong tháng: {unranked.join(", ")}.
            </p>
          )}
        </Panel>

        <Panel
          title="Khuyến nghị hành động"
          subtitle="Mẫu minh họa · sẽ thay bằng khuyến nghị R1–R5 từ dữ liệu"
          action={<span className="rounded-full bg-amber-500/10 px-2 py-1 text-[10px] font-semibold text-amber-600">Minh họa</span>}
        >
          <div className="flex flex-col gap-3">
            {recommendations.map((item, i) => (
              <div key={item.title} className="flex gap-3 rounded-xl border border-border p-3">
                <div className={`grid size-8 shrink-0 place-items-center rounded-lg ${priorityTone[i] ?? toneClass.muted}`}>
                  {i === 0 ? <AlertTriangle size={15} /> : i === 1 ? <Activity size={15} /> : <Sparkles size={15} />}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-xs font-semibold leading-5 text-foreground">{item.title}</p>
                    <span className={`shrink-0 rounded-full px-2 py-0.5 text-[9px] font-semibold ${priorityTone[i] ?? toneClass.muted}`}>{item.priority}</span>
                  </div>
                  <p className="mt-1 text-[10px] leading-relaxed text-muted-foreground">{item.detail}</p>
                </div>
              </div>
            ))}
          </div>
        </Panel>
      </div>
    </>
  )
}
