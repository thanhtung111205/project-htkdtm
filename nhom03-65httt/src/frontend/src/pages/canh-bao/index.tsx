import { useCallback, useEffect, useMemo, useState } from "react"
import { Activity, AlertCircle, CheckCircle2, LoaderCircle, PlayCircle, RefreshCw, RotateCcw, ShieldCheck, UserCheck } from "lucide-react"
import { toast } from "sonner"

import { useAuth } from "@/auth/AuthContext"
import { AlertExplain } from "@/components/alerts/AlertExplain"
import { FilterPills, PageHeading, toneClass } from "@/components/shared/common"
import { fetchAlerts, updateAlertStatus, type AlertItem, type AlertStatusValue } from "@/services/api"
import { formatMetric, metricLabel } from "./metric"

/**
 * A4: cảnh báo thật từ dw.fact_alert (quy tắc N4 và T7 sinh ra), không dùng dữ liệu minh họa.
 * Admin đổi trạng thái mới -> đang xử lý -> đã xử lý (PATCH /alerts/{id}/status, lưu vào CSDL); viewer chỉ xem.
 * Khi xử lý xong, admin ghi kết quả; hệ thống lưu người xử lý, thời điểm và tính thời gian phản hồi (migration 0014).
 */

const formatHours = (hours: number) =>
  hours >= 24
    ? `${(hours / 24).toLocaleString("vi-VN", { maximumFractionDigits: 1 })} ngày`
    : `${hours.toLocaleString("vi-VN", { maximumFractionDigits: 1 })} giờ`

const formatDateTime = (value: string) =>
  new Date(value).toLocaleString("vi-VN", { hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit", year: "numeric" })

type View = "can_xu_ly" | "da_xu_ly"

const SEVERITY_LABEL: Record<AlertItem["severity"], string> = { cao: "Cao", trung_binh: "Trung bình", thap: "Thấp" }
const SEVERITY_TONE: Record<AlertItem["severity"], string> = {
  cao: toneClass.negative,
  trung_binh: toneClass.neutral,
  thap: toneClass.info,
}
const STATUS_LABEL: Record<AlertStatusValue, string> = { moi: "Mới", dang_xu_ly: "Đang xử lý", da_xu_ly: "Đã xử lý" }
const STATUS_TONE: Record<AlertStatusValue, string> = {
  moi: toneClass.negative,
  dang_xu_ly: toneClass.info,
  da_xu_ly: toneClass.positive,
}
function formatDate(value: string) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString("vi-VN")
}

export default function CanhBaoPage() {
  const { role } = useAuth()
  const isAdmin = role === "admin"

  const [view, setView] = useState<View>("can_xu_ly")
  const [severity, setSeverity] = useState("Tất cả")
  const [department, setDepartment] = useState("")
  const [openAlerts, setOpenAlerts] = useState<AlertItem[]>([])
  const [doneAlerts, setDoneAlerts] = useState<AlertItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [updating, setUpdating] = useState<number | null>(null)
  const [noteFor, setNoteFor] = useState<number | null>(null)
  const [noteText, setNoteText] = useState("")

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      // API mặc định trả cảnh báo chưa xử lý (mới và đang xử lý); đã xử lý lấy riêng.
      const [open, done] = await Promise.all([fetchAlerts({ limit: 200 }), fetchAlerts({ status: "da_xu_ly", limit: 200 })])
      setOpenAlerts(open.items)
      setDoneAlerts(done.items)
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không tải được cảnh báo")
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const source = view === "can_xu_ly" ? openAlerts : doneAlerts
  const departments = useMemo(
    () =>
      Array.from(new Set([...openAlerts, ...doneAlerts].map((a) => a.responsible_department).filter(Boolean))) as string[],
    [openAlerts, doneAlerts]
  )
  const shown = useMemo(
    () =>
      source.filter(
        (a) =>
          (severity === "Tất cả" || SEVERITY_LABEL[a.severity] === severity) &&
          (!department || a.responsible_department === department)
      ),
    [source, severity, department]
  )

  const changeStatus = async (alert: AlertItem, next: AlertStatusValue, note?: string) => {
    setUpdating(alert.alert_key)
    try {
      const updated = await updateAlertStatus(alert.alert_key, next, note)
      setNoteFor(null)
      setNoteText("")
      const others = (items: AlertItem[]) => items.filter((a) => a.alert_key !== alert.alert_key)
      if (next === "da_xu_ly") {
        setOpenAlerts(others)
        setDoneAlerts((items) => [updated, ...others(items)])
      } else {
        setDoneAlerts(others)
        setOpenAlerts((items) => {
          const exists = items.some((a) => a.alert_key === alert.alert_key)
          return exists ? items.map((a) => (a.alert_key === alert.alert_key ? updated : a)) : [updated, ...items]
        })
      }
      toast.success(`${updated.platform_name}: chuyển sang "${STATUS_LABEL[next]}"`)
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không đổi được trạng thái")
    } finally {
      setUpdating(null)
    }
  }

  const counts = {
    moi: openAlerts.filter((a) => a.status === "moi").length,
    dang_xu_ly: openAlerts.filter((a) => a.status === "dang_xu_ly").length,
    da_xu_ly: doneAlerts.length,
  }
  const timed = doneAlerts.filter((a) => typeof a.response_hours === "number")
  const avgResponse = timed.length
    ? timed.reduce((sum, a) => sum + (a.response_hours as number), 0) / timed.length
    : null

  return (
    <>
      <PageHeading
        eyebrow="THEO DÕI CHỦ ĐỘNG"
        title="Cảnh báo & khuyến nghị"
        description="Cảnh báo sinh tự động khi tỷ lệ tiêu cực vượt ngưỡng (trung bình 8 kỳ + 2 độ lệch chuẩn), kèm hành động đề xuất và bộ phận phụ trách."
      />

      <div className="mb-4 grid grid-cols-3 gap-3">
        {(Object.keys(counts) as AlertStatusValue[]).map((key) => (
          <div key={key} className="rounded-2xl border border-border bg-card p-4 shadow-sm">
            <div className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">{STATUS_LABEL[key]}</div>
            <div className="mt-1 text-2xl font-semibold text-foreground">{loading ? "…" : counts[key]}</div>
            {key === "da_xu_ly" && !loading && avgResponse !== null && (
              <div className="mt-1 text-[11px] text-muted-foreground">Phản hồi trung bình {formatHours(avgResponse)}</div>
            )}
          </div>
        ))}
      </div>

      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <FilterPills
            options={["Cần xử lý", "Đã xử lý"]}
            value={view === "can_xu_ly" ? "Cần xử lý" : "Đã xử lý"}
            onChange={(value) => setView(value === "Cần xử lý" ? "can_xu_ly" : "da_xu_ly")}
          />
          <FilterPills options={["Tất cả", "Cao", "Trung bình", "Thấp"]} value={severity} onChange={setSeverity} />
          {departments.length > 0 && (
            <select
              value={department}
              onChange={(e) => setDepartment(e.target.value)}
              className="rounded-lg border border-border bg-background px-3 py-1.5 text-xs"
            >
              <option value="">Mọi bộ phận</option>
              {departments.map((name) => (
                <option key={name} value={name}>{name}</option>
              ))}
            </select>
          )}
        </div>
        <div className="flex items-center gap-3 text-xs text-muted-foreground">
          {!isAdmin && (
            <span className="flex items-center gap-1"><ShieldCheck size={14} />Chỉ Admin được đổi trạng thái</span>
          )}
          <button onClick={load} className="flex items-center gap-1 rounded-lg border border-border px-3 py-1.5 hover:bg-muted">
            <RefreshCw size={13} className={loading ? "animate-spin" : ""} />Làm mới
          </button>
        </div>
      </div>

      {error && (
        <div className="flex items-start gap-2 rounded-2xl border border-destructive/20 bg-destructive/10 p-4 text-xs text-destructive">
          <AlertCircle className="mt-0.5 size-4 shrink-0" />
          <div>
            <p className="font-semibold">Không tải được cảnh báo</p>
            <p className="mt-0.5">{error}</p>
          </div>
        </div>
      )}

      {loading && !error && (
        <div className="flex items-center justify-center gap-2 py-16 text-xs text-muted-foreground">
          <LoaderCircle className="size-4 animate-spin" />Đang tải cảnh báo từ kho dữ liệu...
        </div>
      )}

      {!loading && !error && (
        <div className="space-y-3">
          {shown.map((alert) => {
            const busy = updating === alert.alert_key
            return (
              <article key={alert.alert_key} className="rounded-2xl border border-border bg-card p-5 shadow-sm">
                <div className="flex flex-col gap-4 sm:flex-row">
                  <div className={`grid size-10 shrink-0 place-items-center rounded-xl ${SEVERITY_TONE[alert.severity]}`}>
                    {alert.status === "da_xu_ly" ? <CheckCircle2 size={19} /> : <Activity size={19} />}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-sm font-semibold text-foreground">
                        {alert.platform_name}
                        {alert.aspect_name ? ` · ${alert.aspect_name}` : ""}: {metricLabel(alert.metric_name)} vượt ngưỡng
                      </h2>
                      <span className={`rounded-full px-2 py-1 text-[9px] font-semibold ${SEVERITY_TONE[alert.severity]}`}>
                        Mức {SEVERITY_LABEL[alert.severity]}
                      </span>
                      <span className={`rounded-full px-2 py-1 text-[9px] font-semibold ${STATUS_TONE[alert.status]}`}>
                        {STATUS_LABEL[alert.status]}
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-muted-foreground">
                      Giá trị <b className="text-foreground">{formatMetric(alert.metric_name, alert.metric_value)}</b>, ngưỡng{" "}
                      {formatMetric(alert.metric_name, alert.threshold)} · phát hiện {formatDate(alert.detected_date)}
                      {alert.notified ? " · đã gửi email" : ""}
                    </p>
                    <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-[1fr_auto]">
                      <div className="rounded-xl bg-muted/60 p-3">
                        <div className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">Hành động đề xuất</div>
                        <p className="mt-1 text-xs leading-relaxed text-foreground/80">
                          {alert.recommended_action || "Chưa có đề xuất, cần rà soát các đánh giá tiêu cực trong kỳ."}
                        </p>
                      </div>
                      <div className="rounded-xl bg-muted/60 p-3 md:min-w-44">
                        <div className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">Bộ phận phụ trách</div>
                        <p className="mt-1 text-xs font-semibold text-foreground">{alert.responsible_department || "Chưa phân công"}</p>
                      </div>
                    </div>
                    {alert.status === "dang_xu_ly" && alert.handled_by && (
                      <p className="mt-3 flex items-center gap-1 text-xs text-muted-foreground">
                        <UserCheck size={14} />Đang xử lý bởi <b className="text-foreground">{alert.handled_by}</b>
                      </p>
                    )}
                    {alert.status === "da_xu_ly" && (alert.handled_by || alert.resolution_note) && (
                      <div className="mt-3 rounded-xl border border-emerald-200 bg-emerald-50/70 p-3 dark:border-emerald-900 dark:bg-emerald-950/30">
                        <div className="text-[10px] font-semibold uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
                          Kết quả xử lý
                        </div>
                        <p className="mt-1 text-xs text-foreground/80">
                          {alert.handled_by ? <b className="text-foreground">{alert.handled_by}</b> : "Không rõ người xử lý"}
                          {alert.handled_at ? ` · xong lúc ${formatDateTime(alert.handled_at)}` : ""}
                          {typeof alert.response_hours === "number" ? ` · phản hồi sau ${formatHours(alert.response_hours)}` : ""}
                        </p>
                        {alert.resolution_note && (
                          <p className="mt-1 whitespace-pre-line text-xs leading-relaxed text-foreground">{alert.resolution_note}</p>
                        )}
                      </div>
                    )}
                    {isAdmin && noteFor === alert.alert_key && (
                      <div className="mt-3 rounded-xl border border-indigo-200 p-3 dark:border-indigo-900">
                        <label htmlFor={`ket-qua-${alert.alert_key}`} className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
                          Ghi chú kết quả xử lý
                        </label>
                        <textarea
                          id={`ket-qua-${alert.alert_key}`}
                          value={noteText}
                          maxLength={1000}
                          rows={3}
                          onChange={(e) => setNoteText(e.target.value)}
                          placeholder="Ví dụ: Đã báo đội phát triển, bản vá 7.150.2 sửa lỗi đăng nhập, theo dõi thêm 2 tuần."
                          className="mt-1 w-full rounded-lg border border-border bg-background p-2 text-xs text-foreground"
                        />
                        <div className="mt-2 flex items-center justify-end gap-2">
                          <span className="mr-auto text-[11px] text-muted-foreground">{noteText.length}/1000</span>
                          <button
                            disabled={busy}
                            onClick={() => {
                              setNoteFor(null)
                              setNoteText("")
                            }}
                            className="rounded-lg border border-border px-3 py-1.5 text-xs font-semibold text-muted-foreground hover:bg-muted"
                          >
                            Hủy
                          </button>
                          <button
                            disabled={busy}
                            onClick={() => changeStatus(alert, "da_xu_ly", noteText)}
                            className="flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                          >
                            {busy ? <LoaderCircle size={14} className="animate-spin" /> : <CheckCircle2 size={14} />}Lưu kết quả
                          </button>
                        </div>
                      </div>
                    )}
                    <AlertExplain alertKey={alert.alert_key} />
                  </div>
                  {isAdmin && (
                    <div className="flex shrink-0 flex-row gap-2 sm:flex-col">
                      {alert.status === "moi" && (
                        <button
                          disabled={busy}
                          onClick={() => changeStatus(alert, "dang_xu_ly")}
                          className="flex items-center justify-center gap-1 rounded-lg border border-border px-3 py-2 text-xs font-semibold text-foreground hover:bg-muted disabled:opacity-50"
                        >
                          <PlayCircle size={14} />Bắt đầu xử lý
                        </button>
                      )}
                      {alert.status !== "da_xu_ly" && (
                        <button
                          disabled={busy || noteFor === alert.alert_key}
                          onClick={() => {
                            setNoteFor(alert.alert_key)
                            setNoteText(alert.resolution_note ?? "")
                          }}
                          className="flex items-center justify-center gap-1 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                        >
                          {busy ? <LoaderCircle size={14} className="animate-spin" /> : <CheckCircle2 size={14} />}Đã xử lý
                        </button>
                      )}
                      {alert.status === "da_xu_ly" && (
                        <button
                          disabled={busy}
                          onClick={() => changeStatus(alert, "moi")}
                          className="flex items-center justify-center gap-1 rounded-lg border border-border px-3 py-2 text-xs font-semibold text-muted-foreground hover:bg-muted disabled:opacity-50"
                        >
                          <RotateCcw size={14} />Mở lại
                        </button>
                      )}
                    </div>
                  )}
                </div>
              </article>
            )
          })}

          {shown.length === 0 && (
            <div className="rounded-2xl border border-dashed border-border px-6 py-12 text-center text-xs text-muted-foreground">
              <CheckCircle2 className="mx-auto mb-2 size-8 text-emerald-500" />
              {source.length === 0 ? (
                view === "can_xu_ly" ? (
                  <>
                    <p className="font-semibold text-foreground">Hiện không có cảnh báo nào cần xử lý</p>
                    <p className="mt-1">
                      Chưa nền tảng nào có tỷ lệ tiêu cực kỳ hai tuần vượt ngưỡng. Hệ thống tự kiểm tra sau mỗi vòng ETL và gửi email khi có cảnh báo mới.
                    </p>
                  </>
                ) : (
                  <p className="font-semibold text-foreground">Chưa có cảnh báo nào được đánh dấu đã xử lý</p>
                )
              ) : (
                <p>Không có cảnh báo khớp bộ lọc đang chọn.</p>
              )}
            </div>
          )}
        </div>
      )}
    </>
  )
}
