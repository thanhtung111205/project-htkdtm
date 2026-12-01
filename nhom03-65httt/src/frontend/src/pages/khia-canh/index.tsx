import { Fragment, useCallback, useEffect, useMemo, useState } from "react"
import { AlertCircle, Inbox, LoaderCircle, RefreshCw } from "lucide-react"

import { PageHeading, Panel, TrialAnalysis, sentimentTone } from "@/components/shared/common"
import {
  fetchKpiAspects,
  fetchPlatforms,
  fetchReviews,
  type AspectCountItem,
  type PlatformItem,
  type ReviewItem,
} from "@/services/api"

const ASPECT_COLUMNS = [
  { key: "Technical", label: "Kỹ thuật" },
  { key: "Academic", label: "Học thuật" },
  { key: "Customer Service", label: "CSKH" },
  { key: "Pricing", label: "Giá" },
] as const

type AspectKey = (typeof ASPECT_COLUMNS)[number]["key"]

const ASPECT_ALIAS: Record<string, AspectKey> = {
  technical: "Technical",
  "kỹ thuật": "Technical",
  ky_thuat: "Technical",
  academic: "Academic",
  "học thuật": "Academic",
  hoc_thuat: "Academic",
  "customer service": "Customer Service",
  customer_service: "Customer Service",
  cskh: "Customer Service",
  pricing: "Pricing",
  "giá": "Pricing",
  gia: "Pricing",
}

function normalizeAspectKey(name: string): AspectKey | null {
  return ASPECT_ALIAS[name.trim().toLowerCase()] ?? null
}

function normalizeSentimentBucket(label: string): "pos" | "neu" | "neg" | null {
  const s = label.trim().toLowerCase()
  if (s === "tich_cuc" || s === "positive" || s === "tích cực") return "pos"
  if (s === "tieu_cuc" || s === "negative" || s === "tiêu cực") return "neg"
  if (s === "trung_tinh" || s === "neutral" || s === "trung tính" || s === "trung lập") return "neu"
  return null
}

function scoreClass(score: number | null) {
  if (score === null) return "bg-muted/50 text-muted-foreground"
  if (score >= 80) return "bg-emerald-500/25 text-emerald-600"
  if (score >= 70) return "bg-emerald-500/10 text-emerald-600"
  if (score >= 60) return "bg-amber-500/20 text-amber-600"
  return "bg-rose-500/20 text-rose-600"
}

function displaySentimentLabel(label: string | null): string {
  if (!label) return "Chưa gán nhãn"
  if (label === "Trung lập") return "Trung tính"
  return label
}

interface Counts {
  pos: number
  neu: number
  neg: number
}

export default function KhiaCanhPage() {
  const [platforms, setPlatforms] = useState<PlatformItem[]>([])
  const [aspectRows, setAspectRows] = useState<AspectCountItem[]>([])
  const [emptyMessage, setEmptyMessage] = useState<string | null>(null)
  const [samples, setSamples] = useState<ReviewItem[]>([])
  const [loading, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<string | null>(null)

  const loadData = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [platformsRes, aspectsRes] = await Promise.all([
        fetchPlatforms().catch(() => [] as PlatformItem[]),
        fetchKpiAspects(),
      ])
      setPlatforms(platformsRes)
      setAspectRows(aspectsRes.data ?? [])
      setEmptyMessage(aspectsRes.message ?? null)

      if (aspectsRes.data && aspectsRes.data.length > 0) {
        try {
          const reviewsRes = await fetchReviews({ page: 1, page_size: 15 })
          const picked = (reviewsRes.items ?? [])
            .filter((item) => Boolean(item.text && item.text.trim().length > 0))
            .slice(0, 3)
          setSamples(picked)
        } catch {
          setSamples([])
        }
      } else {
        setSamples([])
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Không thể tải dữ liệu khía cạnh từ API.")
      setAspectRows([])
      setSamples([])
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadData()
  }, [loadData])

  // Bảng điểm (0–100) theo nền tảng × 4 khía cạnh
  const { groupedPlatforms, cellCounts, mixRows } = useMemo(() => {
    const countsByCell = new Map<string, Counts>()
    const groupByPlatform = new Map<string, "Trong nước" | "Quốc tế">()
    const aspectTotals: Record<AspectKey, Counts> = {
      Technical: { pos: 0, neu: 0, neg: 0 },
      Academic: { pos: 0, neu: 0, neg: 0 },
      "Customer Service": { pos: 0, neu: 0, neg: 0 },
      Pricing: { pos: 0, neu: 0, neg: 0 },
    }

    for (const p of platforms) {
      groupByPlatform.set(p.name, p.groupName === "Trong nước" ? "Trong nước" : "Quốc tế")
    }

    for (const row of aspectRows) {
      const aspKey = normalizeAspectKey(row.aspect_name)
      const bucket = normalizeSentimentBucket(row.sentiment_label)
      if (!aspKey || !bucket) continue

      const grp = row.platform_group === "trong_nuoc" ? "Trong nước" : "Quốc tế"
      if (!groupByPlatform.has(row.platform_name)) {
        groupByPlatform.set(row.platform_name, grp)
      }

      const cellKey = `${row.platform_name}::${aspKey}`
      const curr = countsByCell.get(cellKey) ?? { pos: 0, neu: 0, neg: 0 }
      curr[bucket] += row.count
      countsByCell.set(cellKey, curr)

      aspectTotals[aspKey][bucket] += row.count
    }

    const grouped: Record<"Trong nước" | "Quốc tế", string[]> = {
      "Trong nước": [],
      "Quốc tế": [],
    }
    for (const [name, grp] of groupByPlatform.entries()) {
      grouped[grp].push(name)
    }

    const mix = ASPECT_COLUMNS.map((col) => {
      const c = aspectTotals[col.key]
      const total = c.pos + c.neu + c.neg
      if (total === 0) {
        return { key: col.key, label: col.label, total: 0, positive: 0, neutral: 0, negative: 0 }
      }
      const positive = Math.round((c.pos / total) * 100)
      const neutral = Math.round((c.neu / total) * 100)
      const negative = Math.max(0, 100 - positive - neutral)
      return { key: col.key, label: col.label, total, positive, neutral, negative }
    })

    return { groupedPlatforms: grouped, cellCounts: countsByCell, mixRows: mix }
  }, [aspectRows, platforms])

  const hasData = aspectRows.length > 0

  return (
    <>
      <PageHeading
        eyebrow="TIẾNG NÓI HỌC VIÊN"
        title="Phân tích khía cạnh"
        description="Khám phá điều học viên yêu thích và những điểm cần cải thiện theo 4 khía cạnh."
      />

      <div className="mb-6">
        <TrialAnalysis />
      </div>

      {loading && (
        <Panel title="Phân bố cảm xúc theo khía cạnh" subtitle="Đang kết nối API /api/v1/kpi/aspects">
          <div className="flex h-[240px] flex-col items-center justify-center text-center">
            <LoaderCircle className="mb-2 size-7 animate-spin text-indigo-600" />
            <p className="text-xs font-medium text-muted-foreground">Đang tải dữ liệu khía cạnh từ máy chủ API...</p>
          </div>
        </Panel>
      )}

      {!loading && error && (
        <Panel title="Phân bố cảm xúc theo khía cạnh" subtitle="Kết nối API /api/v1/kpi/aspects">
          <div
            role="alert"
            className="flex h-[240px] flex-col items-center justify-center rounded-xl border border-destructive/20 bg-destructive/10 p-6 text-center"
          >
            <AlertCircle className="mb-2 size-7 text-destructive" />
            <h3 className="text-sm font-semibold text-foreground">Không thể tải dữ liệu khía cạnh</h3>
            <p className="mt-1 max-w-md text-xs text-muted-foreground">{error}</p>
            <button
              type="button"
              onClick={loadData}
              className="mt-4 flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              <RefreshCw className="size-3.5" />
              Thử lại
            </button>
          </div>
        </Panel>
      )}

      {!loading && !error && !hasData && (
        <Panel title="Phân bố cảm xúc theo khía cạnh" subtitle="Dữ liệu thật từ dw.fact_review_aspect">
          <div className="flex h-[240px] flex-col items-center justify-center rounded-xl border border-dashed border-border bg-muted/20 p-6 text-center">
            <Inbox className="mb-2 size-7 text-muted-foreground" />
            <h3 className="text-sm font-semibold text-foreground">Chưa có dữ liệu khía cạnh</h3>
            <p className="mt-1 max-w-lg text-xs text-muted-foreground">
              {emptyMessage || "Bảng dw.fact_review_aspect hiện chưa có dữ liệu. Chạy mô hình M2 để cập nhật."}
            </p>
          </div>
        </Panel>
      )}

      {!loading && !error && hasData && (
        <>
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-[1.45fr_1fr]">
            <Panel
              title="Bản đồ cảm xúc theo khía cạnh"
              subtitle="Điểm cảm xúc chuẩn hóa (0–100) từ dw.fact_review_aspect · cao hơn là tốt hơn"
            >
              <div className="overflow-x-auto">
                <table className="w-full min-w-[520px] border-separate border-spacing-1.5 text-center text-[11px]">
                  <thead>
                    <tr>
                      <th className="pb-2 text-left font-medium text-muted-foreground">Nền tảng</th>
                      {ASPECT_COLUMNS.map((aspect) => (
                        <th key={aspect.key} className="pb-2 font-medium text-muted-foreground">
                          {aspect.label}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {(["Trong nước", "Quốc tế"] as const).map((group) => {
                      const names = groupedPlatforms[group]
                      if (!names.length) return null
                      return (
                        <Fragment key={group}>
                          <tr>
                            <td
                              colSpan={ASPECT_COLUMNS.length + 1}
                              className="pt-2 text-left text-[10px] font-semibold uppercase tracking-wider text-indigo-600"
                            >
                              {group}
                            </td>
                          </tr>
                          {names.map((name) => (
                            <tr key={name}>
                              <td className="py-1 text-left text-xs font-semibold text-foreground">{name}</td>
                              {ASPECT_COLUMNS.map((aspect) => {
                                const c = cellCounts.get(`${name}::${aspect.key}`)
                                const total = c ? c.pos + c.neu + c.neg : 0
                                const score =
                                  c && total > 0 ? Math.round(50 + ((c.pos - c.neg) / total) * 50) : null
                                const tooltip =
                                  score !== null && c
                                    ? `${name} · ${aspect.label}: ${score}/100 (${total} lượt: ${c.pos} tích cực, ${c.neu} trung tính, ${c.neg} tiêu cực)`
                                    : `${name} · ${aspect.label}: chưa có dữ liệu`
                                return (
                                  <td
                                    key={aspect.key}
                                    title={tooltip}
                                    className={`rounded-lg py-3 font-semibold ${scoreClass(score)}`}
                                  >
                                    {score !== null ? score : "–"}
                                  </td>
                                )
                              })}
                            </tr>
                          ))}
                        </Fragment>
                      )
                    })}
                  </tbody>
                </table>
              </div>
              <div className="mt-4 flex items-center justify-end gap-2 text-[10px] text-muted-foreground">
                Thấp <i className="size-3 rounded bg-rose-500/30" />
                <i className="size-3 rounded bg-amber-500/30" />
                <i className="size-3 rounded bg-emerald-500/30" /> Cao
              </div>
            </Panel>

            <Panel
              title="Cơ cấu cảm xúc theo khía cạnh"
              subtitle="Tỷ lệ tích cực, trung tính, tiêu cực trên toàn bộ đánh giá"
            >
              <div className="flex flex-col gap-5 pt-1">
                {mixRows.map((row) => (
                  <div key={row.key}>
                    <div className="mb-2 flex justify-between text-[11px]">
                      <span className="font-medium text-foreground">{row.label}</span>
                      <span className="text-muted-foreground">
                        {row.total > 0
                          ? `${row.positive}% tích cực · ${row.negative}% tiêu cực (${row.total} lượt)`
                          : "Chưa có dữ liệu"}
                      </span>
                    </div>
                    {row.total > 0 && (
                      <div className="flex h-2 overflow-hidden rounded-full bg-muted">
                        <div style={{ width: `${row.positive}%` }} className="bg-emerald-500" />
                        <div style={{ width: `${row.neutral}%` }} className="bg-amber-400" />
                        <div style={{ width: `${row.negative}%` }} className="bg-rose-400" />
                      </div>
                    )}
                  </div>
                ))}
              </div>
              <div className="mt-6 flex gap-4 border-t border-border pt-4 text-[10px] text-muted-foreground">
                <span className="text-emerald-600">● Tích cực</span>
                <span className="text-amber-500">● Trung tính</span>
                <span className="text-rose-500">● Tiêu cực</span>
              </div>
            </Panel>
          </div>

          <Panel
            className="mt-4"
            title="Tiếng nói học viên"
            subtitle="Trích đoạn đánh giá tiêu biểu từ dữ liệu làm sạch"
          >
            {samples.length === 0 ? (
              <p className="py-6 text-center text-xs text-muted-foreground">
                Chưa có trích đoạn đánh giá mẫu phù hợp.
              </p>
            ) : (
              <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                {samples.map((sample) => {
                  const mood = displaySentimentLabel(sample.sentiment)
                  const stars = Math.max(0, Math.min(5, sample.rating ?? 0))
                  return (
                    <article key={sample.review_key} className="rounded-xl border border-border p-4">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[10px] text-muted-foreground">
                          {sample.source} · {sample.platform}
                        </span>
                        <span className={`rounded-full px-2 py-1 text-[9px] font-semibold ${sentimentTone(mood)}`}>
                          {mood}
                        </span>
                      </div>
                      <p className="mt-3 text-xs leading-relaxed text-foreground/80">“{sample.text}”</p>
                      <div className="mt-3 flex items-center justify-between text-[10px] text-muted-foreground">
                        <span>
                          Đánh giá {"★".repeat(stars)}
                          {"☆".repeat(5 - stars)}
                        </span>
                        {sample.aspects.length > 0 && <span>{sample.aspects.join(", ")}</span>}
                      </div>
                    </article>
                  )
                })}
              </div>
            )}
          </Panel>
        </>
      )}
    </>
  )
}
