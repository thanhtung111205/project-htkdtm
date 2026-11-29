import { useCallback, useEffect, useState } from "react"
import { Loader2 } from "lucide-react"
import { toast } from "sonner"

import { Panel, formatNumber, toneClass } from "@/components/shared/common"
import { SOURCE_LABEL, fetchSources, toggleSource, type SourceList, type SourceName, type SourceRow } from "@/services/mo-rong"

const SOURCES: SourceName[] = ["google_play", "app_store", "youtube", "news"]

/**
 * Tab Nguồn dữ liệu (A3): mỗi nền tảng x nguồn có số bản ghi trong kho, ngày dữ liệu mới nhất và công tắc bật/tắt.
 * Tắt một nguồn: vòng chạy kế tiếp (n8n 02:00 hoặc nút Cập nhật dữ liệu) bỏ qua collector đó (app.source_setting).
 */
export default function NguonDuLieuTab() {
  const [state, setState] = useState<SourceList | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState<string | null>(null)

  const load = useCallback(() => {
    fetchSources()
      .then((data) => {
        setState(data)
        setError(null)
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Không tải được nguồn dữ liệu"))
  }, [])

  useEffect(load, [load])

  const flip = async (row: SourceRow) => {
    const key = `${row.platform_id}/${row.source}`
    setBusy(key)
    try {
      await toggleSource(row.platform_id, row.source, !row.enabled)
      toast.success(`${row.enabled ? "Đã tắt" : "Đã bật"} ${SOURCE_LABEL[row.source]} của ${row.platform_id}`)
      load()
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không đổi được trạng thái")
    } finally {
      setBusy(null)
    }
  }

  if (error)
    return (
      <Panel title="Bộ thu thập dữ liệu">
        <p role="alert" className="text-xs text-destructive">{error}</p>
      </Panel>
    )
  if (!state)
    return (
      <Panel title="Bộ thu thập dữ liệu">
        <Loader2 className="mx-auto size-5 animate-spin text-muted-foreground" />
      </Panel>
    )

  const platforms = [...new Set(state.data.map((r) => r.platform_id))]
  const cell = (platform: string, source: SourceName) => state.data.find((r) => r.platform_id === platform && r.source === source)
  const totals = SOURCES.map((s) => state.data.filter((r) => r.source === s).reduce((n, r) => n + r.records, 0))

  return (
    <Panel
      title="Bộ thu thập dữ liệu"
      subtitle={
        state.last_collect_at
          ? `Lần thu thập gần nhất: ${new Date(state.last_collect_at).toLocaleString("vi-VN")} (${state.last_collect_status})`
          : "Chưa có lần thu thập nào được ghi nhận"
      }
    >
      {!state.settings_available && (
        <p className="mb-3 rounded-lg bg-amber-500/10 p-2 text-[11px] text-amber-700">
          CSDL chưa chạy migration 0009 nên chỉ xem được số liệu, chưa bật/tắt nguồn được.
        </p>
      )}
      <div className="overflow-x-auto">
        <table className="w-full min-w-[720px] text-left text-xs">
          <thead>
            <tr className="text-[10px] uppercase tracking-wider text-muted-foreground">
              <th className="pb-3 font-medium">Nền tảng</th>
              {SOURCES.map((s) => (
                <th key={s} className="pb-3 font-medium">{SOURCE_LABEL[s]}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {platforms.map((platform) => (
              <tr key={platform} className="border-t border-border">
                <td className="py-3 font-semibold text-foreground">{platform}</td>
                {SOURCES.map((source) => {
                  const row = cell(platform, source)
                  if (!row) return <td key={source} />
                  const key = `${platform}/${source}`
                  return (
                    <td key={source} className="py-3">
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          role="switch"
                          aria-checked={row.enabled}
                          aria-label={`${SOURCE_LABEL[source]} của ${platform}`}
                          disabled={!state.settings_available || busy === key}
                          onClick={() => flip(row)}
                          className={`relative h-4 w-7 shrink-0 rounded-full transition-colors disabled:opacity-50 ${
                            row.enabled ? "bg-emerald-500" : "bg-muted-foreground/30"
                          }`}
                        >
                          <span className={`absolute top-0.5 size-3 rounded-full bg-white transition-all ${row.enabled ? "left-3.5" : "left-0.5"}`} />
                        </button>
                        <div>
                          <div className="font-medium">{formatNumber(row.records)}</div>
                          <div className="text-[10px] text-muted-foreground">
                            {row.latest_date ? `mới nhất ${new Date(row.latest_date).toLocaleDateString("vi-VN")}` : "chưa có dữ liệu"}
                          </div>
                        </div>
                      </div>
                    </td>
                  )
                })}
              </tr>
            ))}
            <tr className="border-t-2 border-border font-semibold">
              <td className="py-3">Tổng</td>
              {totals.map((n, i) => (
                <td key={SOURCES[i]} className="py-3">
                  <span className={`rounded-full px-2 py-0.5 ${toneClass.brand}`}>{formatNumber(n)}</span>
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>
      <p className="mt-3 text-[10px] text-muted-foreground">
        Google Play, App Store, YouTube: số đánh giá trong dw.fact_review. Báo chí: số bài trong clean.news_article.
      </p>
    </Panel>
  )
}
