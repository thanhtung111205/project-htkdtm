import { useEffect, useMemo, useState } from "react"
import { Legend, PolarAngleAxis, PolarGrid, PolarRadiusAxis, Radar, RadarChart, ResponsiveContainer, Tooltip } from "recharts"
import { Loader2 } from "lucide-react"

import { FilterPills, PageHeading, Panel, formatNumber, toneClass } from "@/components/shared/common"
import { fetchKpi, type KpiPeriod } from "@/services/api"

type SortKey = "bhi" | "rating" | "positive" | "negative" | "reviews"
type Period = "12 tháng gần nhất" | "Tháng gần nhất" | "Toàn bộ"

const RADAR_COLORS = ["#6366f1", "#10b981", "#f59e0b"]
const GROUP_LABEL: Record<string, string> = { trong_nuoc: "Trong nước", quoc_te: "Quốc tế" }
/** Dưới ngưỡng này kết quả trong kỳ dễ dao động: vẫn hiện nhưng gắn nhãn (cùng quy ước với chatbot và trang Tổng quan). */
const MIN_REVIEWS = 30
const PERIODS: Period[] = ["12 tháng gần nhất", "Tháng gần nhất", "Toàn bộ"]

const columns: { label: string; key: SortKey }[] = [
  { label: "Điểm BHI", key: "bhi" },
  { label: "Số sao TB", key: "rating" },
  { label: "Tích cực", key: "positive" },
  { label: "Tiêu cực", key: "negative" },
  { label: "Lượt đánh giá", key: "reviews" },
]

const fmt1 = (v: number) => v.toLocaleString("vi-VN", { minimumFractionDigits: 1, maximumFractionDigits: 1 })
const monthLabel = (iso: string) => `${iso.slice(5, 7)}/${iso.slice(0, 4)}`

interface PlatformRow {
  name: string
  group: string
  reviews: number
  rating: number
  positive: number // 0..100
  negative: number // 0..100
  si: number
  bhi: number
}

/** Gộp các tháng trong kỳ của mỗi nền tảng, trọng số theo số đánh giá của từng tháng. */
function aggregate(rows: KpiPeriod[]): PlatformRow[] {
  const map = new Map<string, { group: string; n: number; rating: number; pos: number; neg: number; si: number; bhi: number; nRating: number; nBhi: number }>()
  for (const r of rows) {
    const n = r.new_review_count
    if (!n || r.positive_rate == null || r.negative_rate == null || r.sentiment_index == null) continue
    const m = map.get(r.platform_name) ?? { group: r.platform_group, n: 0, rating: 0, pos: 0, neg: 0, si: 0, bhi: 0, nRating: 0, nBhi: 0 }
    m.n += n
    m.pos += r.positive_rate * n
    m.neg += r.negative_rate * n
    m.si += r.sentiment_index * n
    if (r.avg_rating != null) {
      m.rating += r.avg_rating * n
      m.nRating += n
    }
    if (r.bhi != null) {
      m.bhi += r.bhi * n
      m.nBhi += n
    }
    map.set(r.platform_name, m)
  }
  return [...map.entries()].map(([name, m]) => ({
    name,
    group: GROUP_LABEL[m.group] ?? m.group,
    reviews: m.n,
    rating: m.nRating ? m.rating / m.nRating : 0,
    positive: (m.pos / m.n) * 100,
    negative: (m.neg / m.n) * 100,
    si: m.si / m.n,
    bhi: m.nBhi ? m.bhi / m.nBhi : 0,
  }))
}

/** Các trục radar quy về 0-100; số sao quy đổi giống công thức BHI: (sao - 1) / 4 x 100. */
function radarValue(p: PlatformRow, metric: string, maxReviews: number): number {
  switch (metric) {
    case "Tích cực":
      return Math.round(p.positive)
    case "Ít tiêu cực":
      return Math.round(100 - p.negative)
    case "Số sao":
      return Math.round(((p.rating - 1) / 4) * 100)
    case "BHI":
      return Math.round(p.bhi)
    default:
      return maxReviews ? Math.round((p.reviews / maxReviews) * 100) : 0
  }
}

export default function SoSanhPage() {
  const [all, setAll] = useState<KpiPeriod[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [filter, setFilter] = useState("Tất cả")
  const [period, setPeriod] = useState<Period>("12 tháng gần nhất")
  const [sortKey, setSortKey] = useState<SortKey>("bhi")
  const [selected, setSelected] = useState<string[]>(["DUOLINGO", "ELSA Speak", "HOCMAI"])

  useEffect(() => {
    let cancelled = false
    fetchKpi()
      .then((res) => !cancelled && setAll(res.data))
      .catch((e: Error) => !cancelled && setError(e.message))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [])

  const latestMonth = useMemo(() => all.reduce((max, r) => (r.month > max ? r.month : max), ""), [all])

  const { platforms, rangeLabel } = useMemo(() => {
    if (!latestMonth) return { platforms: [] as PlatformRow[], rangeLabel: "" }
    let inPeriod = all
    let label = "toàn bộ dữ liệu"
    if (period === "Tháng gần nhất") {
      inPeriod = all.filter((r) => r.month === latestMonth)
      label = `tháng ${monthLabel(latestMonth)}`
    } else if (period === "12 tháng gần nhất") {
      const d = new Date(`${latestMonth}T00:00:00`)
      d.setMonth(d.getMonth() - 11)
      const from = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-01`
      inPeriod = all.filter((r) => r.month >= from)
      label = `${monthLabel(from)} đến ${monthLabel(latestMonth)}`
    }
    return { platforms: aggregate(inPeriod), rangeLabel: label }
  }, [all, latestMonth, period])

  const rows = useMemo(
    () =>
      platforms
        .filter((p) => filter === "Tất cả" || p.group === filter)
        .slice()
        // tiêu cực: thấp hơn là tốt nên xếp tăng dần; các cột khác giảm dần
        .sort((a, b) => (sortKey === "negative" ? a.negative - b.negative : b[sortKey] - a[sortKey])),
    [platforms, filter, sortKey],
  )

  const maxReviews = Math.max(0, ...platforms.map((p) => p.reviews))
  const radarData = useMemo(
    () =>
      ["Tích cực", "Ít tiêu cực", "Số sao", "BHI", "Độ phủ"].map((metric) => {
        const row: Record<string, string | number> = { metric }
        for (const name of selected) {
          const platform = platforms.find((p) => p.name === name)
          if (platform) row[name] = radarValue(platform, metric, maxReviews)
        }
        return row
      }),
    [selected, platforms, maxReviews],
  )

  const toggle = (name: string) =>
    setSelected((current) =>
      current.includes(name)
        ? current.filter((v) => v !== name)
        : current.length < 3
          ? [...current, name]
          : current,
    )

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center gap-2 text-sm text-muted-foreground">
        <Loader2 size={16} className="animate-spin" /> Đang tải số liệu từ kho dữ liệu…
      </div>
    )
  }

  return (
    <>
      <PageHeading
        eyebrow="PHÂN TÍCH CẠNH TRANH"
        title="So sánh nền tảng"
        description="Đối chiếu hiệu suất thương hiệu và cảm nhận học viên giữa 9 nền tảng."
      />

      {error || platforms.length === 0 ? (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
          {error ? `Không tải được số liệu: ${error}` : "Kho dữ liệu chưa có KPI. Hãy chạy ETL ở trang Quản trị."}
        </div>
      ) : (
        <>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <FilterPills options={["Tất cả", "Trong nước", "Quốc tế"]} value={filter} onChange={setFilter} />
              <FilterPills options={PERIODS} value={period} onChange={(v) => setPeriod(v as Period)} />
            </div>
            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              <span className="rounded-full bg-emerald-500/10 px-2 py-1 text-[10px] font-semibold text-emerald-600">
                Dữ liệu thật
              </span>
              <span>
                {rangeLabel} · {rows.length}/{platforms.length} nền tảng
              </span>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 xl:grid-cols-[1.3fr_1fr]">
            <Panel
              title="Bảng xếp hạng"
              subtitle="Chọn tiêu đề cột để sắp xếp. Các chỉ số gộp theo số đánh giá của từng tháng trong kỳ."
            >
              <div className="overflow-x-auto">
                <table className="w-full min-w-[680px] text-left text-xs">
                  <thead>
                    <tr className="text-[10px] uppercase tracking-wider text-muted-foreground">
                      <th className="pb-3 font-medium">Nền tảng</th>
                      {columns.map((column) => (
                        <th
                          key={column.key}
                          className="cursor-pointer select-none pb-3 font-medium hover:text-foreground"
                          onClick={() => setSortKey(column.key)}
                        >
                          {column.label} {sortKey === column.key ? (column.key === "negative" ? "↑" : "↓") : ""}
                        </th>
                      ))}
                      <th className="pb-3 font-medium">Nhóm</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((p, i) => (
                      <tr key={p.name} className="border-t border-border">
                        <td className="py-3.5">
                          <div className="flex items-center gap-2.5">
                            <span className="grid size-6 place-items-center rounded-md bg-muted text-[10px] font-semibold text-muted-foreground">
                              {i + 1}
                            </span>
                            <span className="font-semibold text-foreground">{p.name}</span>
                            {p.reviews < MIN_REVIEWS && (
                              <span
                                className="rounded-full bg-amber-500/10 px-1.5 py-0.5 text-[9px] font-semibold text-amber-600"
                                title={`Dưới ${MIN_REVIEWS} đánh giá trong kỳ: kết quả dễ dao động`}
                              >
                                ít dữ liệu
                              </span>
                            )}
                          </div>
                        </td>
                        <td>
                          <span className={`rounded-md px-2 py-1 font-semibold ${toneClass.brand}`}>{fmt1(p.bhi)}</span>
                        </td>
                        <td>★ {fmt1(p.rating)}</td>
                        <td className="font-medium text-emerald-600">{fmt1(p.positive)}%</td>
                        <td className="font-medium text-rose-500">{fmt1(p.negative)}%</td>
                        <td className="text-muted-foreground">{formatNumber(p.reviews)}</td>
                        <td>
                          <span
                            className={`rounded-full px-2 py-1 text-[9px] ${
                              p.group === "Trong nước" ? toneClass.info : toneClass.brand
                            }`}
                          >
                            {p.group}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Panel>

            <Panel title="Bản đồ năng lực" subtitle="Chọn tối đa 3 nền tảng. Mọi trục quy về thang 0 đến 100.">
              <div className="mb-3 flex flex-wrap gap-2">
                {platforms.map((p) => (
                  <button
                    key={p.name}
                    onClick={() => toggle(p.name)}
                    className={`cursor-pointer rounded-full border px-2.5 py-1 text-[10px] ${
                      selected.includes(p.name)
                        ? "border-indigo-300 bg-indigo-500/10 text-indigo-600"
                        : "border-border text-muted-foreground hover:bg-muted"
                    }`}
                  >
                    {selected.includes(p.name) && <span className="mr-1">✓</span>}
                    {p.name}
                  </button>
                ))}
              </div>
              <div className="h-[330px]">
                {selected.length === 0 ? (
                  <div className="grid h-full place-items-center text-xs text-muted-foreground">
                    Chọn ít nhất một nền tảng để xem biểu đồ.
                  </div>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <RadarChart data={radarData} outerRadius="70%">
                      <PolarGrid stroke="hsl(var(--border))" />
                      <PolarAngleAxis dataKey="metric" tick={{ fontSize: 11, fill: "hsl(var(--muted-foreground))" }} />
                      <PolarRadiusAxis domain={[0, 100]} tick={false} axisLine={false} />
                      {selected.map((name, index) => (
                        <Radar
                          key={name}
                          name={name}
                          dataKey={name}
                          stroke={RADAR_COLORS[index % RADAR_COLORS.length]}
                          fill={RADAR_COLORS[index % RADAR_COLORS.length]}
                          fillOpacity={0.14}
                        />
                      ))}
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                    </RadarChart>
                  </ResponsiveContainer>
                )}
              </div>
              <p className="mt-2 text-[10px] leading-relaxed text-muted-foreground">
                Số sao quy đổi (sao − 1) / 4 × 100 như công thức BHI. Độ phủ là số đánh giá so với nền tảng nhiều đánh giá
                nhất trong kỳ.
              </p>
            </Panel>
          </div>
        </>
      )}
    </>
  )
}
