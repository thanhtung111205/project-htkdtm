import { Fragment, useEffect, useMemo, useState } from "react"
import { Loader2 } from "lucide-react"

import { FilterPills, PageHeading, Panel, TrialAnalysis, formatNumber, sentimentTone } from "@/components/shared/common"
import { fetchKpiAspects, fetchReviews, type AspectCountItem, type ReviewItem } from "@/services/api"

export const ASPECTS = ["Technical", "Academic", "Customer Service", "Pricing"] as const
export const ASPECT_VI: Record<string, string> = {
  Technical: "Kỹ thuật",
  Academic: "Học thuật",
  "Customer Service": "CSKH",
  Pricing: "Giá",
}
const GROUP_VI: Record<string, string> = { trong_nuoc: "Trong nước", quoc_te: "Quốc tế" }
const MIN_MENTIONS = 20
type Period = "12 tháng gần nhất" | "Toàn bộ"

export interface AspectCell {
  positive: number
  neutral: number
  negative: number
  total: number
  /** Điểm 0-100: tỷ lệ tích cực trên tổng lượt nhắc có cảm xúc tích cực hoặc tiêu cực */
  score: number | null
}

/** Gộp dòng (nền tảng, khía cạnh, nhãn, số lượng) của /kpi/aspects thành ô cho bản đồ nhiệt. Hàm thuần để kiểm thử. */
export function buildAspectMatrix(rows: AspectCountItem[]) {
  const cells = new Map<string, AspectCell>()
  const groups = new Map<string, string>()
  const overall = new Map<string, AspectCell>()
  const empty = (): AspectCell => ({ positive: 0, neutral: 0, negative: 0, total: 0, score: null })
  for (const row of rows) {
    if (!ASPECTS.includes(row.aspect_name as (typeof ASPECTS)[number])) continue
    groups.set(row.platform_name, row.platform_group)
    for (const map of [cells, overall]) {
      const key = map === cells ? `${row.platform_name}|${row.aspect_name}` : row.aspect_name
      const cell = map.get(key) ?? empty()
      if (row.sentiment_label === "tich_cuc") cell.positive += row.count
      else if (row.sentiment_label === "tieu_cuc") cell.negative += row.count
      else cell.neutral += row.count
      cell.total += row.count
      map.set(key, cell)
    }
  }
  for (const map of [cells, overall]) {
    for (const cell of map.values()) {
      const polar = cell.positive + cell.negative
      cell.score = cell.total >= MIN_MENTIONS && polar > 0 ? Math.round((cell.positive / polar) * 100) : null
    }
  }
  const platforms = [...groups.entries()].sort(([a], [b]) => a.localeCompare(b))
  return { cells, overall, platforms }
}

function scoreClass(score: number | null) {
  if (score === null) return "bg-muted text-muted-foreground"
  if (score >= 70) return "bg-emerald-500/25 text-emerald-700"
  if (score >= 55) return "bg-emerald-500/10 text-emerald-600"
  if (score >= 40) return "bg-amber-500/20 text-amber-700"
  return "bg-rose-500/20 text-rose-700"
}

function monthsAgo(n: number) {
  const d = new Date()
  d.setMonth(d.getMonth() - n)
  return d.toISOString().slice(0, 10)
}

export default function KhiaCanhPage() {
  const [period, setPeriod] = useState<Period>("12 tháng gần nhất")
  const [rows, setRows] = useState<AspectCountItem[] | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [aspect, setAspect] = useState<string>("Technical")
  const [samples, setSamples] = useState<ReviewItem[]>([])

  useEffect(() => {
    setRows(null)
    fetchKpiAspects(period === "Toàn bộ" ? {} : { start_date: monthsAgo(12) })
      .then((r) => {
        setRows(r.data)
        setMessage(r.message)
        setError(null)
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Không tải được dữ liệu khía cạnh"))
  }, [period])

  useEffect(() => {
    fetchReviews({ aspect, sentiment: "Tiêu cực", page_size: 3 })
      .then((r) => setSamples(r.items))
      .catch(() => setSamples([]))
  }, [aspect])

  const matrix = useMemo(() => buildAspectMatrix(rows ?? []), [rows])
  const totalMentions = [...matrix.overall.values()].reduce((n, c) => n + c.total, 0)

  return (
    <>
      <PageHeading
        eyebrow="TIẾNG NÓI HỌC VIÊN"
        title="Phân tích khía cạnh"
        description="Cảm xúc theo 4 khía cạnh do mô hình M2 (PhoBERT ABSA) chấm trên đánh giá thật trong kho."
      />

      <div className="mb-6">
        <TrialAnalysis />
      </div>

      <div className="mb-4 flex items-center justify-between gap-3">
        <FilterPills options={["12 tháng gần nhất", "Toàn bộ"]} value={period} onChange={(v) => setPeriod(v as Period)} />
        {rows && <span className="text-xs text-muted-foreground">{formatNumber(totalMentions)} lượt nhắc khía cạnh</span>}
      </div>

      {error && <p role="alert" className="mb-4 rounded-lg bg-destructive/10 p-3 text-xs text-destructive">{error}</p>}
      {!rows && !error && <Loader2 className="mx-auto my-10 size-6 animate-spin text-muted-foreground" />}
      {rows && rows.length === 0 && (
        <Panel title="Chưa có dữ liệu khía cạnh">
          <p className="text-xs text-muted-foreground">
            {message ?? "Bảng dw.fact_review_aspect chưa có dòng nào."} Chạy{" "}
            <code>python src/ml/aspects/score_aspects.py --scorer ml.aspects.m2_phobert_model:predict_aspects</code> để chấm M2.
          </p>
        </Panel>
      )}

      {rows && rows.length > 0 && (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-[1.45fr_1fr]">
          <Panel title="Bản đồ cảm xúc theo khía cạnh" subtitle={`Điểm 0–100 = tỷ lệ tích cực trên (tích cực + tiêu cực); ô xám: dưới ${MIN_MENTIONS} lượt nhắc`}>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[520px] border-separate border-spacing-1.5 text-center text-[11px]">
                <thead>
                  <tr>
                    <th className="pb-2 text-left font-medium text-muted-foreground">Nền tảng</th>
                    {ASPECTS.map((a) => (
                      <th key={a} className="pb-2 font-medium text-muted-foreground">{ASPECT_VI[a]}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {["trong_nuoc", "quoc_te"].map((group) => (
                    <Fragment key={group}>
                      <tr>
                        <td colSpan={ASPECTS.length + 1} className="pt-2 text-left text-[10px] font-semibold uppercase tracking-wider text-indigo-600">
                          {GROUP_VI[group]}
                        </td>
                      </tr>
                      {matrix.platforms
                        .filter(([, g]) => g === group)
                        .map(([name]) => (
                          <tr key={name}>
                            <td className="py-1 text-left text-xs font-semibold text-foreground">{name}</td>
                            {ASPECTS.map((a) => {
                              const cell = matrix.cells.get(`${name}|${a}`)
                              return (
                                <td
                                  key={a}
                                  data-testid={`o-${name}-${a}`}
                                  title={cell ? `${cell.total} lượt nhắc: ${cell.positive} tích cực, ${cell.neutral} trung tính, ${cell.negative} tiêu cực` : "không có lượt nhắc"}
                                  className={`rounded-lg py-3 font-semibold ${scoreClass(cell?.score ?? null)}`}
                                >
                                  {cell?.score ?? "–"}
                                </td>
                              )
                            })}
                          </tr>
                        ))}
                    </Fragment>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>

          <Panel title="Cơ cấu cảm xúc theo khía cạnh" subtitle="Toàn bộ nền tảng trong kỳ đã chọn">
            <div className="flex flex-col gap-5 pt-1">
              {ASPECTS.map((a) => {
                const c = matrix.overall.get(a)
                if (!c || !c.total) return null
                const pct = (n: number) => Math.round((n / c.total) * 100)
                return (
                  <div key={a}>
                    <div className="mb-2 flex justify-between text-[11px]">
                      <span className="font-medium text-foreground">{ASPECT_VI[a]} <span className="text-muted-foreground">({formatNumber(c.total)})</span></span>
                      <span className="text-muted-foreground">{pct(c.positive)}% tích cực · {pct(c.negative)}% tiêu cực</span>
                    </div>
                    <div className="flex h-2 overflow-hidden rounded-full bg-muted">
                      <div style={{ width: `${pct(c.positive)}%` }} className="bg-emerald-500" />
                      <div style={{ width: `${pct(c.neutral)}%` }} className="bg-amber-400" />
                      <div style={{ width: `${pct(c.negative)}%` }} className="bg-rose-400" />
                    </div>
                  </div>
                )
              })}
            </div>
            <div className="mt-6 flex gap-4 border-t border-border pt-4 text-[10px] text-muted-foreground">
              <span className="text-emerald-600">● Tích cực</span>
              <span className="text-amber-500">● Trung tính</span>
              <span className="text-rose-500">● Tiêu cực</span>
            </div>
          </Panel>
        </div>
      )}

      <Panel
        className="mt-4"
        title="Tiếng nói học viên"
        subtitle="Đánh giá tiêu cực gần nhất có nhắc khía cạnh đang chọn (dữ liệu đã che thông tin cá nhân)"
        action={<FilterPills options={ASPECTS.map((a) => ASPECT_VI[a])} value={ASPECT_VI[aspect]}
                              onChange={(v) => setAspect(ASPECTS.find((a) => ASPECT_VI[a] === v) ?? "Technical")} />}
      >
        {samples.length === 0 ? (
          <p className="text-xs text-muted-foreground">Chưa có đánh giá phù hợp.</p>
        ) : (
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            {samples.map((s) => (
              <article key={s.review_key} className="rounded-xl border border-border p-4">
                <div className="flex items-center justify-between">
                  <span className="text-[10px] text-muted-foreground">{s.source} · {s.platform}</span>
                  {s.sentiment && <span className={`rounded-full px-2 py-1 text-[9px] font-semibold ${sentimentTone(s.sentiment)}`}>{s.sentiment}</span>}
                </div>
                <p className="mt-3 line-clamp-5 text-xs leading-relaxed text-foreground/80">“{s.text}”</p>
                {s.rating && <div className="mt-3 text-[10px] text-muted-foreground">Đánh giá {"★".repeat(s.rating)}{"☆".repeat(5 - s.rating)}</div>}
              </article>
            ))}
          </div>
        )}
      </Panel>
    </>
  )
}
