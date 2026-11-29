import { useCallback, useEffect, useRef, useState } from "react"
import { AlertCircle, CheckCircle2, ChevronDown, LoaderCircle, RefreshCw, XCircle } from "lucide-react"
import { toast } from "sonner"

import { Panel, toneClass } from "@/components/shared/common"
import {
  ApiError,
  fetchPlatforms,
  fetchRefreshStatus,
  triggerRefresh,
  type RefreshJob,
  type RefreshStatus,
} from "@/services/api"

const POLL_MS = 3000

const JOB_LABEL: Record<string, { text: string; tone: string }> = {
  running: { text: "Đang chạy", tone: toneClass.info },
  success: { text: "Hoàn tất", tone: toneClass.positive },
  failed: { text: "Lỗi", tone: toneClass.negative },
  skipped: { text: "Bỏ qua (đang có vòng khác)", tone: toneClass.neutral },
}

const CYCLE_LABEL: Record<string, string> = {
  success: "thành công",
  partial: "một phần (có nguồn lỗi)",
  failed: "thất bại",
  dry_run: "chạy thử, không ghi vào kho",
}

function formatTime(iso?: string | null) {
  if (!iso) return "—"
  const date = new Date(iso)
  return Number.isNaN(date.getTime()) ? iso : date.toLocaleString("vi-VN")
}

function elapsedSeconds(iso: string) {
  return Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 1000))
}

function JobBadge({ job }: { job: RefreshJob }) {
  const label = JOB_LABEL[job.status] ?? { text: job.status, tone: toneClass.muted }
  return <span className={`rounded-full px-2 py-1 text-[10px] font-semibold ${label.tone}`}>{label.text}</span>
}

/**
 * A1: nút "Cập nhật dữ liệu ngay" cho admin.
 * API gọi webhook n8n (khóa nằm ở máy chủ), n8n gọi etl-runner chạy thu thập + ETL; trang hỏi tiến độ mỗi 3 giây khi đang chạy.
 */
export default function RefreshPanel() {
  const [status, setStatus] = useState<RefreshStatus | null>(null)
  const [statusError, setStatusError] = useState<string | null>(null)
  const [platforms, setPlatforms] = useState<string[]>([])
  const [platform, setPlatform] = useState("")
  const [dryRun, setDryRun] = useState(false)
  const [skipCollect, setSkipCollect] = useState(false)
  const [count, setCount] = useState(100)
  const [submitting, setSubmitting] = useState(false)
  const [showLog, setShowLog] = useState(false)
  const [, setTick] = useState(0)
  const watchedJob = useRef<string | null>(null)

  const loadStatus = useCallback(async () => {
    try {
      const next = await fetchRefreshStatus()
      setStatus(next)
      setStatusError(null)
      // Vòng mình vừa bấm đã xong: báo kết quả một lần.
      if (watchedJob.current && !next.running && next.last_job?.job_id === watchedJob.current) {
        const job = next.last_job
        watchedJob.current = null
        if (job.status === "success") {
          toast.success(`Cập nhật dữ liệu xong sau ${job.seconds ?? "?"} giây` +
            (job.cycle_status ? ` (${CYCLE_LABEL[job.cycle_status] ?? job.cycle_status})` : ""))
        } else {
          toast.error(`Vòng cập nhật kết thúc với trạng thái: ${JOB_LABEL[job.status]?.text ?? job.status}`)
        }
      }
    } catch (err) {
      setStatusError(err instanceof Error ? err.message : "Không đọc được tiến độ")
    }
  }, [])

  useEffect(() => {
    loadStatus()
    fetchPlatforms()
      .then((items) => setPlatforms(items.map((item) => item.name)))
      .catch(() => setPlatforms([]))
  }, [loadStatus])

  const running = Boolean(status?.running)

  // Hỏi tiến độ định kỳ khi đang chạy; đồng hồ đếm giây chạy cùng.
  useEffect(() => {
    if (!running) return
    const poll = window.setInterval(loadStatus, POLL_MS)
    const clock = window.setInterval(() => setTick((value) => value + 1), 1000)
    return () => {
      window.clearInterval(poll)
      window.clearInterval(clock)
    }
  }, [running, loadStatus])

  const start = async () => {
    setSubmitting(true)
    try {
      const started = await triggerRefresh({
        only: platform ? [platform] : [],
        count,
        dry_run: dryRun,
        skip_collect: skipCollect,
      })
      watchedJob.current = started.job_id
      toast.success(`Đã bắt đầu cập nhật (mã ${started.job_id})`)
      await loadStatus()
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        toast.info("Đang có một vòng cập nhật chạy, chờ vòng này xong.")
        await loadStatus()
      } else if (err instanceof ApiError && err.status === 429) {
        const wait = err.body?.retry_after
        toast.warning(`Vừa cập nhật xong, thử lại sau ${wait ?? "ít"} giây.`)
      } else {
        toast.error(err instanceof Error ? err.message : "Không bắt đầu được vòng cập nhật")
      }
    } finally {
      setSubmitting(false)
    }
  }

  const current = status?.current
  const last = status?.last_job
  const tail = (current ?? last)?.output_tail ?? []

  return (
    <Panel
      title="Cập nhật dữ liệu"
      subtitle="Chạy ngay một vòng thu thập và ETL qua n8n (ngoài lịch tự động 02:00 hằng ngày)"
      className="mb-6"
      action={
        <button
          onClick={start}
          disabled={running || submitting || Boolean(statusError)}
          className="flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {running || submitting ? <LoaderCircle size={14} className="animate-spin" /> : <RefreshCw size={14} />}
          {running ? "Đang cập nhật..." : "Cập nhật dữ liệu ngay"}
        </button>
      }
    >
      {statusError && (
        <div className="mb-4 flex items-start gap-2 rounded-lg border border-amber-500/20 bg-amber-500/10 p-3 text-xs text-amber-700 dark:text-amber-400">
          <AlertCircle className="mt-0.5 size-4 shrink-0" />
          <div>
            <p className="font-semibold">Chưa kết nối được bộ chạy cập nhật</p>
            <p className="mt-0.5">{statusError}</p>
            <p className="mt-1 text-[11px] opacity-80">
              Cần bật dịch vụ tự động hóa: <code>docker compose --profile automation up -d</code>
            </p>
          </div>
        </div>
      )}

      <div className="mb-4 grid grid-cols-1 gap-3 text-xs sm:grid-cols-4">
        <label className="flex flex-col gap-1">
          <span className="text-[11px] font-medium text-muted-foreground">Nền tảng</span>
          <select
            value={platform}
            onChange={(e) => setPlatform(e.target.value)}
            disabled={running}
            className="rounded-lg border border-border bg-background px-3 py-2"
          >
            <option value="">Tất cả 9 nền tảng</option>
            {platforms.map((name) => (
              <option key={name} value={name}>{name}</option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-[11px] font-medium text-muted-foreground">Số đánh giá mới tối đa mỗi nguồn</span>
          <input
            type="number"
            min={1}
            max={500}
            value={count}
            disabled={running}
            onChange={(e) => setCount(Math.min(500, Math.max(1, Number(e.target.value) || 1)))}
            className="rounded-lg border border-border bg-background px-3 py-2"
          />
        </label>
        <label className="flex items-center gap-2 pt-5">
          <input type="checkbox" checked={dryRun} disabled={running} onChange={(e) => setDryRun(e.target.checked)} />
          <span>Chạy thử (không ghi vào kho)</span>
        </label>
        <label className="flex items-center gap-2 pt-5">
          <input type="checkbox" checked={skipCollect} disabled={running} onChange={(e) => setSkipCollect(e.target.checked)} />
          <span>Bỏ thu thập, chỉ chạy ETL</span>
        </label>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="rounded-xl border border-border p-3 text-xs">
          <div className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">Vòng hiện tại</div>
          {current ? (
            <div className="mt-2 space-y-1">
              <div className="flex items-center gap-2"><JobBadge job={current} /><span className="text-muted-foreground">mã {current.job_id}</span></div>
              <div>Bắt đầu: {formatTime(current.started_at)}</div>
              <div>Đã chạy: <b>{elapsedSeconds(current.started_at)} giây</b></div>
            </div>
          ) : (
            <div className="mt-2 text-muted-foreground">Không có vòng nào đang chạy</div>
          )}
        </div>

        <div className="rounded-xl border border-border p-3 text-xs">
          <div className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">Lần bấm gần nhất</div>
          {last ? (
            <div className="mt-2 space-y-1">
              <div className="flex items-center gap-2">
                {last.status === "success" ? <CheckCircle2 size={14} className="text-emerald-600" /> : <XCircle size={14} className="text-rose-600" />}
                <JobBadge job={last} />
              </div>
              <div>Kết thúc: {formatTime(last.finished_at)} ({last.seconds ?? "?"} giây)</div>
              {last.cycle_status && <div>Kết quả vòng: {CYCLE_LABEL[last.cycle_status] ?? last.cycle_status}</div>}
            </div>
          ) : (
            <div className="mt-2 text-muted-foreground">Chưa bấm lần nào từ khi bộ chạy khởi động</div>
          )}
        </div>

        <div className="rounded-xl border border-border p-3 text-xs">
          <div className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">Lịch tự động</div>
          <div className="mt-2 space-y-1">
            <div>Vòng ghi nhật ký gần nhất: {formatTime(status?.last_logged_cycle?.started_at)}</div>
            {status?.last_logged_cycle?.status && (
              <div>Trạng thái: {CYCLE_LABEL[status.last_logged_cycle.status] ?? status.last_logged_cycle.status}</div>
            )}
            <div>Chạy thành công liên tiếp: <b>{status?.consecutive_days ?? 0} ngày</b></div>
          </div>
        </div>
      </div>

      {tail.length > 0 && (
        <div className="mt-3">
          <button
            onClick={() => setShowLog((value) => !value)}
            className="flex items-center gap-1 text-[11px] font-medium text-muted-foreground hover:text-foreground"
          >
            <ChevronDown size={14} className={showLog ? "rotate-180" : ""} />
            {showLog ? "Ẩn" : "Xem"} nhật ký bộ chạy ({tail.length} dòng cuối)
          </button>
          {showLog && (
            <pre className="mt-2 max-h-64 overflow-auto rounded-lg bg-muted/60 p-3 text-[10px] leading-relaxed text-foreground/80">
              {tail.join("\n")}
            </pre>
          )}
        </div>
      )}
    </Panel>
  )
}
