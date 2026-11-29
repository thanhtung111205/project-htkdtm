import { useEffect, useState } from "react"
import { ChevronDown, Loader2 } from "lucide-react"

import { Panel, formatNumber, toneClass } from "@/components/shared/common"
import {
  fetchDataQuality,
  fetchEtlRuns,
  fetchEtlSummary,
  type EtlRun,
  type QualityRow,
  type RunSummary,
} from "@/services/mo-rong"

const STATUS_TONE: Record<string, string> = {
  success: toneClass.positive,
  partial: toneClass.neutral,
  failed: toneClass.negative,
  dry_run: toneClass.muted,
  running: toneClass.info,
}
const STATUS_LABEL: Record<string, string> = {
  success: "Thành công",
  partial: "Một phần",
  failed: "Lỗi",
  dry_run: "Chạy thử",
  running: "Đang chạy",
}
const STEP_LABEL: Record<string, string> = {
  collect: "Thu thập",
  raw: "Nạp raw",
  clean: "Làm sạch",
  dw: "Nạp kho",
  score: "Chấm M1",
  score_aspects: "Chấm M2",
  platform_period: "Tổng hợp tháng",
  app_version: "Phiên bản",
  alert: "Cảnh báo",
  news: "Báo chí",
  news_score: "Cảm xúc báo chí",
}

export function StatusBadge({ status }: { status: string }) {
  return (
    <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${STATUS_TONE[status] ?? toneClass.muted}`}>
      {STATUS_LABEL[status] ?? status}
    </span>
  )
}

/**
 * Tab Nhật ký (A2): dw.etl_run_log theo từng vòng chạy (mở để xem từng bước) và dw.data_quality_log của vòng gần nhất.
 */
export default function NhatKyTab() {
  const [runs, setRuns] = useState<EtlRun[] | null>(null)
  const [summary, setSummary] = useState<RunSummary | null>(null)
  const [quality, setQuality] = useState<QualityRow[]>([])
  const [open, setOpen] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    Promise.all([fetchEtlRuns(15), fetchEtlSummary(14), fetchDataQuality()])
      .then(([r, s, q]) => {
        setRuns(r.data)
        setSummary(s)
        setQuality(q.data)
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Không tải được nhật ký"))
  }, [])

  if (error)
    return (
      <Panel title="Nhật ký hoạt động">
        <p role="alert" className="text-xs text-destructive">{error}</p>
      </Panel>
    )
  if (!runs || !summary)
    return (
      <Panel title="Nhật ký hoạt động">
        <Loader2 className="mx-auto size-5 animate-spin text-muted-foreground" />
      </Panel>
    )

  const maxRuns = Math.max(1, ...summary.days.map((d) => d.runs))

  return (
    <div className="flex flex-col gap-4">
      <Panel
        title="Vòng chạy 14 ngày gần nhất"
        subtitle={`Tự chạy ${summary.consecutive_days} ngày liên tiếp · lần gần nhất ${
          summary.last_run_at ? new Date(summary.last_run_at).toLocaleString("vi-VN") : "chưa có"
        }`}
        action={summary.last_status ? <StatusBadge status={summary.last_status} /> : undefined}
      >
        <div className="flex h-24 items-end gap-1.5" aria-label="Số vòng chạy theo ngày">
          {summary.days.map((d) => (
            <div key={d.day} className="flex flex-1 flex-col items-center gap-1" title={`${d.day}: ${d.runs} vòng, ${d.rows_inserted} dòng mới`}>
              <div className="flex w-full flex-col-reverse overflow-hidden rounded" style={{ height: `${(d.runs / maxRuns) * 72}px` }}>
                <div className="bg-emerald-500" style={{ flex: d.success }} />
                <div className="bg-rose-400" style={{ flex: d.failed }} />
                <div className="bg-muted-foreground/30" style={{ flex: Math.max(0, d.runs - d.success - d.failed) }} />
              </div>
              <span className="text-[9px] text-muted-foreground">
                {d.day.slice(8, 10)}/{d.day.slice(5, 7)}
              </span>
            </div>
          ))}
        </div>
      </Panel>

      <Panel title="Các vòng chạy" subtitle="Bấm một vòng để xem từng bước">
        <ul className="flex flex-col">
          {runs.map((run) => (
            <li key={run.run_id} className="border-t border-border first:border-0">
              <button
                type="button"
                aria-expanded={open === run.run_id}
                onClick={() => setOpen(open === run.run_id ? null : run.run_id)}
                className="flex w-full items-center gap-3 py-3 text-left text-xs"
              >
                <StatusBadge status={run.status} />
                <span className="font-medium text-foreground">{new Date(run.started_at).toLocaleString("vi-VN")}</span>
                <span className="text-muted-foreground">
                  {run.steps.length} bước · {formatNumber(run.rows_inserted)} đánh giá mới
                </span>
                <span className="ml-auto font-mono text-[10px] text-muted-foreground">{run.run_id}</span>
                <ChevronDown size={14} className={`transition-transform ${open === run.run_id ? "rotate-180" : ""}`} />
              </button>
              {open === run.run_id && (
                <table className="mb-3 w-full text-left text-[11px]">
                  <thead>
                    <tr className="text-[10px] uppercase text-muted-foreground">
                      <th className="pb-1">Bước</th>
                      <th>Trạng thái</th>
                      <th>Đọc</th>
                      <th>Thêm</th>
                      <th>Loại</th>
                      <th>Lỗi</th>
                    </tr>
                  </thead>
                  <tbody>
                    {run.steps.map((step, i) => (
                      <tr key={`${step.step}-${i}`} className="border-t border-border/60">
                        <td className="py-1.5">{STEP_LABEL[step.step] ?? step.step}</td>
                        <td>
                          <StatusBadge status={step.status} />
                        </td>
                        <td>{step.rows_read ?? "–"}</td>
                        <td>{step.rows_inserted ?? "–"}</td>
                        <td>{step.rows_dropped ?? "–"}</td>
                        <td className="max-w-[260px] truncate text-destructive" title={step.error_message ?? ""}>
                          {step.error_message ?? ""}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </li>
          ))}
        </ul>
      </Panel>

      <Panel title="Kiểm tra chất lượng dữ liệu" subtitle="Kết quả của vòng kiểm tra gần nhất (dw.data_quality_log)">
        {quality.length === 0 ? (
          <p className="text-xs text-muted-foreground">Chưa có kết quả kiểm tra.</p>
        ) : (
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="text-[10px] uppercase text-muted-foreground">
                <th className="pb-2">Kiểm tra</th>
                <th>Nguồn</th>
                <th>Đã kiểm</th>
                <th>Lỗi</th>
                <th>Tỷ lệ</th>
              </tr>
            </thead>
            <tbody>
              {quality.map((q, i) => (
                <tr key={`${q.check_type}-${q.source_name}-${i}`} className="border-t border-border">
                  <td className="py-2 font-medium">{q.check_type}</td>
                  <td className="text-muted-foreground">{q.source_name ?? "tất cả"}</td>
                  <td>{formatNumber(q.rows_checked)}</td>
                  <td className={q.rows_failed ? "text-rose-600" : "text-emerald-600"}>{formatNumber(q.rows_failed)}</td>
                  <td>{(q.fail_rate * 100).toFixed(1).replace(".", ",")}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Panel>
    </div>
  )
}
