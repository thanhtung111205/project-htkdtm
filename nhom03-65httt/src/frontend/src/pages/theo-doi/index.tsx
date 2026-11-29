import { useCallback, useEffect, useState } from "react"
import { BellRing, Loader2, Plus, Trash2 } from "lucide-react"
import { toast } from "sonner"

import { PageHeading, Panel, toneClass } from "@/components/shared/common"
import { fetchPlatforms, type AlertItem, type PlatformItem } from "@/services/api"
import {
  METRIC_LABEL,
  SEVERITY_LABEL,
  addFollow,
  fetchFollows,
  fetchMyAlerts,
  markMyAlertsSeen,
  removeFollow,
  updateFollow,
  type FollowItem,
  type Severity,
} from "@/services/mo-rong"

const SEVERITIES: Severity[] = ["thap", "trung_binh", "cao"]
const severityTone: Record<string, string> = { cao: toneClass.negative, trung_binh: toneClass.neutral, thap: toneClass.info }

/**
 * Cá nhân hóa: mỗi người chọn nền tảng muốn theo dõi, mức độ cảnh báo tối thiểu và loại chỉ số,
 * rồi xem hộp cảnh báo riêng (GET /api/v1/me/alerts). Danh sách gắn với tài khoản, không dùng chung.
 */
export default function TheoDoiPage() {
  const [platforms, setPlatforms] = useState<PlatformItem[]>([])
  const [follows, setFollows] = useState<FollowItem[]>([])
  const [alerts, setAlerts] = useState<AlertItem[]>([])
  const [unseen, setUnseen] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [newPlatform, setNewPlatform] = useState("")
  const [newSeverity, setNewSeverity] = useState<Severity>("trung_binh")

  const reload = useCallback(async () => {
    try {
      const [f, a] = await Promise.all([fetchFollows(), fetchMyAlerts()])
      setFollows(f)
      setAlerts(a.data)
      setUnseen(a.unseen)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không tải được danh sách theo dõi")
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchPlatforms().then(setPlatforms).catch(() => setPlatforms([]))
    reload()
  }, [reload])

  const followed = new Set(follows.map((f) => f.platform_name.toLowerCase()))
  const available = platforms.filter((p) => !followed.has(p.name.toLowerCase()))

  const add = async () => {
    if (!newPlatform) return
    try {
      await addFollow({ platform_name: newPlatform, min_severity: newSeverity, metrics: [] })
      toast.success(`Đã theo dõi ${newPlatform}`)
      setNewPlatform("")
      reload()
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không thêm được")
    }
  }

  const change = async (item: FollowItem, patch: { min_severity?: Severity; metrics?: string[] }) => {
    try {
      const updated = await updateFollow(item.platform_name, patch)
      setFollows((list) => list.map((f) => (f.platform_name === item.platform_name ? { ...f, ...updated } : f)))
      reload()
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không cập nhật được")
    }
  }

  const toggleMetric = (item: FollowItem, metric: string) => {
    const set = new Set(item.metrics)
    if (set.has(metric)) set.delete(metric)
    else set.add(metric)
    change(item, { metrics: [...set] })
  }

  const remove = async (item: FollowItem) => {
    try {
      await removeFollow(item.platform_name)
      toast.success(`Đã bỏ theo dõi ${item.platform_name}`)
      reload()
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không xóa được")
    }
  }

  const seen = async () => {
    await markMyAlertsSeen()
    reload()
  }

  return (
    <>
      <PageHeading
        eyebrow="CÁ NHÂN HÓA"
        title="Nền tảng theo dõi"
        description="Chọn nền tảng bạn quan tâm và mức độ cảnh báo muốn nhận; hộp cảnh báo riêng chỉ hiện những gì khớp cấu hình."
      />

      {error && (
        <div role="alert" className="mb-4 rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-xs text-destructive">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[1.1fr_1fr]">
        <Panel title="Danh sách theo dõi" subtitle="Để trống loại chỉ số = nhận mọi loại cảnh báo">
          <div className="mb-4 flex flex-wrap items-end gap-2">
            <label className="text-xs">
              <span className="mb-1 block text-muted-foreground">Nền tảng</span>
              <select
                aria-label="Chọn nền tảng"
                value={newPlatform}
                onChange={(e) => setNewPlatform(e.target.value)}
                className="h-8 rounded-lg border border-border bg-background px-2 text-xs"
              >
                <option value="">-- chọn --</option>
                {available.map((p) => (
                  <option key={p.name} value={p.name}>
                    {p.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-xs">
              <span className="mb-1 block text-muted-foreground">Mức tối thiểu</span>
              <select
                aria-label="Mức độ tối thiểu"
                value={newSeverity}
                onChange={(e) => setNewSeverity(e.target.value as Severity)}
                className="h-8 rounded-lg border border-border bg-background px-2 text-xs"
              >
                {SEVERITIES.map((s) => (
                  <option key={s} value={s}>
                    {SEVERITY_LABEL[s]}
                  </option>
                ))}
              </select>
            </label>
            <button
              type="button"
              onClick={add}
              disabled={!newPlatform}
              className="flex h-8 items-center gap-1 rounded-lg bg-indigo-600 px-3 text-xs font-semibold text-white disabled:opacity-40"
            >
              <Plus size={14} /> Theo dõi
            </button>
          </div>

          {loading ? (
            <Loader2 className="mx-auto size-5 animate-spin text-muted-foreground" />
          ) : follows.length === 0 ? (
            <p className="py-6 text-center text-xs text-muted-foreground">Bạn chưa theo dõi nền tảng nào.</p>
          ) : (
            <ul className="flex flex-col gap-3">
              {follows.map((item) => (
                <li key={item.platform_name} className="rounded-xl border border-border p-3 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2 font-semibold text-foreground">
                      <BellRing size={14} className="text-indigo-600" /> {item.platform_name}
                      {item.unseen_alerts > 0 && (
                        <span className="rounded-full bg-rose-500 px-1.5 text-[10px] text-white">{item.unseen_alerts} mới</span>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      <select
                        aria-label={`Mức độ ${item.platform_name}`}
                        value={item.min_severity}
                        onChange={(e) => change(item, { min_severity: e.target.value as Severity })}
                        className="h-7 rounded-md border border-border bg-background px-1.5 text-[11px]"
                      >
                        {SEVERITIES.map((s) => (
                          <option key={s} value={s}>
                            từ {SEVERITY_LABEL[s].toLowerCase()}
                          </option>
                        ))}
                      </select>
                      <button
                        type="button"
                        aria-label={`Bỏ theo dõi ${item.platform_name}`}
                        onClick={() => remove(item)}
                        className="rounded-md p-1 text-muted-foreground hover:bg-destructive/10 hover:text-destructive"
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </div>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {Object.entries(METRIC_LABEL).map(([metric, label]) => {
                      const on = item.metrics.includes(metric)
                      return (
                        <button
                          key={metric}
                          type="button"
                          aria-pressed={on}
                          onClick={() => toggleMetric(item, metric)}
                          className={`rounded-full border px-2 py-0.5 text-[10px] ${
                            on ? "border-indigo-500 bg-indigo-500/10 text-indigo-600" : "border-border text-muted-foreground"
                          }`}
                        >
                          {label}
                        </button>
                      )
                    })}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Panel>

        <Panel
          title="Cảnh báo của tôi"
          subtitle={`${alerts.length} cảnh báo khớp cấu hình · ${unseen} chưa xem`}
          action={
            unseen > 0 ? (
              <button type="button" onClick={seen} className="rounded-lg border border-border px-2 py-1 text-[11px]">
                Đánh dấu đã xem
              </button>
            ) : undefined
          }
        >
          {alerts.length === 0 ? (
            <p className="py-6 text-center text-xs text-muted-foreground">Chưa có cảnh báo nào cho các nền tảng bạn theo dõi.</p>
          ) : (
            <ul className="flex max-h-[520px] flex-col gap-2 overflow-y-auto">
              {alerts.map((a) => (
                <li key={a.alert_key} className="rounded-xl border border-border p-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-foreground">
                      {a.platform_name} · {METRIC_LABEL[a.metric_name.split(":")[0]] ?? a.metric_name}
                      {a.aspect_name ? ` (${a.aspect_name})` : ""}
                    </span>
                    <span className={`rounded-full px-2 py-0.5 text-[10px] ${severityTone[a.severity]}`}>{SEVERITY_LABEL[a.severity]}</span>
                  </div>
                  <div className="mt-1 text-[10px] text-muted-foreground">
                    {new Date(a.detected_at).toLocaleString("vi-VN")} · {a.responsible_department ?? "chưa gán bộ phận"}
                  </div>
                  {a.recommended_action && <p className="mt-1.5 leading-relaxed text-foreground/80">{a.recommended_action}</p>}
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </div>
    </>
  )
}
