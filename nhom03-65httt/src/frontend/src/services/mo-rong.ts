/**
 * API bổ sung cùng migration 0008: đăng ký, người dùng, nguồn dữ liệu, sự kiện, nhật ký ETL, theo dõi nền tảng,
 * khuyến nghị, guest token Superset. Tách khỏi api.ts để không sửa chung một tệp.
 */
import { API_BASE_URL, fetchApi, type AlertItem } from "./api"

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: body === undefined ? undefined : JSON.stringify(body),
})

// ---------------------------------------------------------------- đăng ký và người dùng
export interface RegisterBody {
  username: string
  password: string
  full_name?: string
  email?: string
}

export interface UserAccount {
  user_id: number
  username: string
  full_name: string | null
  email: string | null
  role: "admin" | "viewer"
  is_active: boolean
  created_at: string
  last_login_at: string | null
}

export interface UserList {
  total: number
  data: UserAccount[]
  env_accounts: { username: string; role: string }[]
}

/** Đăng ký không cần token nên gọi fetch trực tiếp (fetchApi tự chuyển về /login khi 401). */
export async function registerAccount(body: RegisterBody): Promise<UserAccount> {
  const response = await fetch(`${API_BASE_URL}/auth/register`, json("POST", body))
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    const detail = data?.detail
    const message =
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? "Thông tin chưa hợp lệ: tên đăng nhập 3 đến 40 ký tự (chữ thường không dấu, số, dấu chấm, gạch dưới), mật khẩu từ 8 ký tự"
          : `Lỗi ${response.status}`
    throw new Error(message)
  }
  return data as UserAccount
}

export const fetchUsers = () => fetchApi<UserList>("/users")
export const updateUser = (id: number, body: { role?: "admin" | "viewer"; is_active?: boolean }) =>
  fetchApi<UserAccount>(`/users/${id}`, json("PATCH", body))
export const resetUserPassword = (id: number, password: string) =>
  fetchApi<void>(`/users/${id}/password`, json("POST", { password }))

// ---------------------------------------------------------------- nguồn dữ liệu
export type SourceName = "google_play" | "app_store" | "youtube" | "news"

export interface SourceRow {
  platform_id: string
  platform_group: string
  source: SourceName
  enabled: boolean
  records: number
  latest_date: string | null
  updated_at: string | null
  updated_by: string | null
}

export interface SourceList {
  data: SourceRow[]
  last_collect_at: string | null
  last_collect_status: string | null
  settings_available: boolean
}

export const fetchSources = () => fetchApi<SourceList>("/admin/sources")
export const toggleSource = (platformId: string, source: SourceName, enabled: boolean) =>
  fetchApi<SourceRow>(`/admin/sources/${encodeURIComponent(platformId)}/${source}`, json("PATCH", { enabled }))

// ---------------------------------------------------------------- sự kiện
export type EventType = "cap_nhat" | "khuyen_mai" | "mua_thi" | "su_co"

export interface EventBody {
  event_type: EventType
  start_date: string
  end_date: string | null
  description: string
  platform_name: string | null
  needs_review: boolean
}

export interface EventItem extends EventBody {
  event_key: number
}

export const fetchEvents = (params: { platform?: string; event_type?: EventType } = {}) => {
  const q = new URLSearchParams()
  if (params.platform) q.set("platform", params.platform)
  if (params.event_type) q.set("event_type", params.event_type)
  const qs = q.toString()
  return fetchApi<{ total: number; data: EventItem[] }>(`/events${qs ? `?${qs}` : ""}`)
}
export const createEvent = (body: EventBody) => fetchApi<EventItem>("/events", json("POST", body))
export const updateEvent = (key: number, body: EventBody) => fetchApi<EventItem>(`/events/${key}`, json("PUT", body))
export const deleteEvent = (key: number) => fetchApi<void>(`/events/${key}`, json("DELETE"))

// ---------------------------------------------------------------- nhật ký ETL (A2)
export interface RunStep {
  step: string
  status: string
  started_at: string
  finished_at: string | null
  rows_read: number | null
  rows_inserted: number | null
  rows_dropped: number | null
  error_message: string | null
}

export interface EtlRun {
  run_id: string
  started_at: string
  finished_at: string | null
  status: string
  rows_inserted: number
  steps: RunStep[]
}

export interface RunSummary {
  days: { day: string; runs: number; success: number; failed: number; rows_inserted: number }[]
  consecutive_days: number
  last_run_at: string | null
  last_status: string | null
}

export interface QualityRow {
  checked_at: string
  run_id: string | null
  source_name: string | null
  check_type: string | null
  rows_checked: number
  rows_failed: number
  fail_rate: number
  details: string | null
}

export const fetchEtlRuns = (limit = 15) => fetchApi<{ total: number; data: EtlRun[] }>(`/admin/etl-runs?limit=${limit}`)
export const fetchEtlSummary = (days = 14) => fetchApi<RunSummary>(`/admin/etl-runs/summary?days=${days}`)
export const fetchDataQuality = (runId?: string) =>
  fetchApi<{ run_id: string | null; data: QualityRow[] }>(
    `/admin/data-quality${runId ? `?run_id=${encodeURIComponent(runId)}` : ""}`
  )

// ---------------------------------------------------------------- theo dõi nền tảng
export type Severity = "thap" | "trung_binh" | "cao"

export interface FollowItem {
  platform_name: string
  min_severity: Severity
  metrics: string[]
  note: string | null
  created_at: string
  updated_at: string
  unseen_alerts: number
}

export const fetchFollows = () => fetchApi<FollowItem[]>("/me/follows")
export const addFollow = (body: { platform_name: string; min_severity: Severity; metrics: string[]; note?: string }) =>
  fetchApi<FollowItem>("/me/follows", json("POST", body))
export const updateFollow = (platform: string, body: { min_severity?: Severity; metrics?: string[]; note?: string }) =>
  fetchApi<FollowItem>(`/me/follows/${encodeURIComponent(platform)}`, json("PATCH", body))
export const removeFollow = (platform: string) =>
  fetchApi<void>(`/me/follows/${encodeURIComponent(platform)}`, json("DELETE"))
export const fetchMyAlerts = () => fetchApi<{ total: number; unseen: number; data: AlertItem[] }>("/me/alerts")
export const markMyAlertsSeen = () => fetchApi<void>("/me/alerts/seen", json("POST"))

// ---------------------------------------------------------------- khuyến nghị
export interface Insight {
  key: string
  title: string
  finding: string
  action: string
  department: string
  severity: "info" | "warning" | "critical"
}

export const fetchInsights = () => fetchApi<{ month: string | null; data: Insight[] }>("/insights")

// ---------------------------------------------------------------- Superset guest token
export interface GuestToken {
  slug: string
  embedded_id: string
  token: string
  superset_domain: string
}

export const fetchGuestToken = (slug: string) =>
  fetchApi<GuestToken>(`/superset/guest-token?slug=${encodeURIComponent(slug)}`)

// ---------------------------------------------------------------- nhãn tiếng Việt dùng chung
export const SOURCE_LABEL: Record<SourceName, string> = {
  google_play: "Google Play",
  app_store: "App Store",
  youtube: "YouTube",
  news: "Báo chí",
}

export const EVENT_LABEL: Record<EventType, string> = {
  cap_nhat: "Cập nhật",
  khuyen_mai: "Khuyến mãi",
  mua_thi: "Mùa thi",
  su_co: "Sự cố",
}

export const SEVERITY_LABEL: Record<Severity, string> = { thap: "Thấp", trung_binh: "Trung bình", cao: "Cao" }

export const METRIC_LABEL: Record<string, string> = {
  negative_rate_2w: "Tỷ lệ tiêu cực 2 tuần",
  app_version_negative_rate: "Phiên bản bị chê",
  aspect_negative_rate: "Khía cạnh tiêu cực",
  forecast_sentiment_drop: "Dự báo giảm",
  share_of_voice_drop: "Mất tỷ trọng",
}
