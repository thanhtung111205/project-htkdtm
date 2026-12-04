/**
 * Bộ lọc của trang Review Explorer (D17): đọc/ghi tham số URL, tạo tham số gọi API và chip bộ lọc đang bật.
 *
 * Tham số URL (dashboard D11 và link chia sẻ dùng đúng các tên này):
 *   platform, aspect, version, lang, sentiment, source, rating, from, to, q, misaligned=1, page
 * Không có tham số = không lọc. Hàm ở đây thuần (không gọi API, không đụng DOM) nên kiểm thử trực tiếp được.
 */

import type { ReviewFilterParams } from "@/services/api"

export const ALL_PLATFORMS = "Tất cả nền tảng"
export const ALL_SOURCES = "Tất cả nguồn"
export const ALL_SENTIMENTS = "Tất cả cảm xúc"
export const ALL_ASPECTS = "Tất cả khía cạnh"
export const ALL_LANGS = "Tất cả ngôn ngữ"
export const ALL_RATINGS = "Tất cả số sao"

/**
 * Năm khía cạnh khai báo trong kho (dw.dim_aspect, ràng buộc CHECK). Dùng khi GET /api/v1/aspects/list lỗi
 * hoặc chưa có dữ liệu M2. Tên tiếng Anh vì API lọc theo đúng aspect_name trong kho.
 */
export const DEFAULT_ASPECTS: readonly string[] = ["Technical", "Academic", "Customer Service", "Pricing", "Other"]

export const SOURCE_OPTIONS = [
  { label: ALL_SOURCES, value: ALL_SOURCES },
  { label: "Google Play", value: "google_play" },
  { label: "App Store", value: "app_store_vn" },
  { label: "YouTube", value: "youtube" },
]

export const SENTIMENT_OPTIONS = [ALL_SENTIMENTS, "Tích cực", "Trung lập", "Tiêu cực"]

export const LANG_OPTIONS = [
  { label: ALL_LANGS, value: ALL_LANGS },
  { label: "Tiếng Việt", value: "vi" },
  { label: "Ngôn ngữ khác", value: "other" },
]

export const RATING_OPTIONS = [
  { label: ALL_RATINGS, value: ALL_RATINGS },
  ...[5, 4, 3, 2, 1].map((n) => ({ label: `${n} sao`, value: String(n) })),
]

export interface ReviewFilters {
  q: string
  platform: string
  source: string
  sentiment: string
  aspect: string
  rating: string
  lang: string
  version: string
  from: string
  to: string
  misaligned: boolean
  page: number
}

export const EMPTY_FILTERS: ReviewFilters = {
  q: "",
  platform: ALL_PLATFORMS,
  source: ALL_SOURCES,
  sentiment: ALL_SENTIMENTS,
  aspect: ALL_ASPECTS,
  rating: ALL_RATINGS,
  lang: ALL_LANGS,
  version: "",
  from: "",
  to: "",
  misaligned: false,
  page: 1,
}

const SENTIMENT_ALIASES: Record<string, string> = {
  tich_cuc: "Tích cực",
  positive: "Tích cực",
  trung_tinh: "Trung lập",
  neutral: "Trung lập",
  tieu_cuc: "Tiêu cực",
  negative: "Tiêu cực",
}

const SOURCE_VALUES = SOURCE_OPTIONS.map((o) => o.value)
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/

/** Đọc bộ lọc từ URL. Giá trị sai (số sao ngoài 1-5, ngày sai định dạng, nguồn lạ) bị bỏ qua thay vì làm hỏng trang. */
export function parseFilters(sp: URLSearchParams): ReviewFilters {
  const get = (name: string) => (sp.get(name) ?? "").trim()

  const sentimentRaw = get("sentiment")
  const sentiment = SENTIMENT_ALIASES[sentimentRaw.toLowerCase()] ?? sentimentRaw
  const rating = get("rating")
  const lang = get("lang").toLowerCase()
  const source = get("source")
  const page = Number.parseInt(get("page"), 10)

  return {
    q: get("q"),
    platform: get("platform") || ALL_PLATFORMS,
    source: SOURCE_VALUES.includes(source) ? source : ALL_SOURCES,
    sentiment: SENTIMENT_OPTIONS.includes(sentiment) ? sentiment : ALL_SENTIMENTS,
    aspect: get("aspect") || ALL_ASPECTS,
    rating: /^[1-5]$/.test(rating) ? rating : ALL_RATINGS,
    lang: lang === "vi" || lang === "other" ? lang : ALL_LANGS,
    version: get("version"),
    from: DATE_RE.test(get("from")) ? get("from") : "",
    to: DATE_RE.test(get("to")) ? get("to") : "",
    misaligned: get("misaligned") === "1",
    page: Number.isFinite(page) && page > 1 ? page : 1,
  }
}

/** Ghi bộ lọc ra URL: chỉ ghi giá trị khác mặc định, trang 1 không ghi. */
export function filtersToSearchParams(filters: ReviewFilters): URLSearchParams {
  const sp = new URLSearchParams()
  if (filters.q) sp.set("q", filters.q)
  if (filters.platform !== ALL_PLATFORMS) sp.set("platform", filters.platform)
  if (filters.source !== ALL_SOURCES) sp.set("source", filters.source)
  if (filters.sentiment !== ALL_SENTIMENTS) sp.set("sentiment", filters.sentiment)
  if (filters.aspect !== ALL_ASPECTS) sp.set("aspect", filters.aspect)
  if (filters.rating !== ALL_RATINGS) sp.set("rating", filters.rating)
  if (filters.lang !== ALL_LANGS) sp.set("lang", filters.lang)
  if (filters.version) sp.set("version", filters.version)
  if (filters.from) sp.set("from", filters.from)
  if (filters.to) sp.set("to", filters.to)
  if (filters.misaligned) sp.set("misaligned", "1")
  if (filters.page > 1) sp.set("page", String(filters.page))
  return sp
}

/** Tham số gửi GET /api/v1/reviews. Không có bộ lọc nào bật thì chỉ còn page và page_size. */
export function filtersToApiParams(filters: ReviewFilters, pageSize: number): ReviewFilterParams {
  return {
    platform: filters.platform !== ALL_PLATFORMS ? filters.platform : undefined,
    source: filters.source !== ALL_SOURCES ? filters.source : undefined,
    sentiment: filters.sentiment !== ALL_SENTIMENTS ? filters.sentiment : undefined,
    aspect: filters.aspect !== ALL_ASPECTS ? filters.aspect : undefined,
    rating: filters.rating !== ALL_RATINGS ? Number(filters.rating) : undefined,
    lang: filters.lang !== ALL_LANGS ? filters.lang : undefined,
    version: filters.version || undefined,
    start_date: filters.from || undefined,
    end_date: filters.to || undefined,
    keyword: filters.q || undefined,
    misaligned_only: filters.misaligned,
    page: filters.page,
    page_size: pageSize,
  }
}

export interface FilterChip {
  /** Tên trường trong ReviewFilters cần xóa khi bấm chip */
  fields: (keyof ReviewFilters)[]
  label: string
}

const LANG_LABELS: Record<string, string> = { vi: "Tiếng Việt", other: "Ngôn ngữ khác" }

/** Chip cho từng bộ lọc đang bật. Khoảng ngày gộp một chip. */
export function activeFilterChips(filters: ReviewFilters): FilterChip[] {
  const chips: FilterChip[] = []
  if (filters.q) chips.push({ fields: ["q"], label: `Từ khóa: ${filters.q}` })
  if (filters.platform !== ALL_PLATFORMS) chips.push({ fields: ["platform"], label: `Nền tảng: ${filters.platform}` })
  if (filters.source !== ALL_SOURCES) {
    const label = SOURCE_OPTIONS.find((o) => o.value === filters.source)?.label ?? filters.source
    chips.push({ fields: ["source"], label: `Nguồn: ${label}` })
  }
  if (filters.aspect !== ALL_ASPECTS) chips.push({ fields: ["aspect"], label: `Khía cạnh: ${filters.aspect}` })
  if (filters.sentiment !== ALL_SENTIMENTS) chips.push({ fields: ["sentiment"], label: `Cảm xúc: ${filters.sentiment}` })
  if (filters.rating !== ALL_RATINGS) chips.push({ fields: ["rating"], label: `Số sao: ${filters.rating}` })
  if (filters.lang !== ALL_LANGS) chips.push({ fields: ["lang"], label: `Ngôn ngữ: ${LANG_LABELS[filters.lang]}` })
  if (filters.version) chips.push({ fields: ["version"], label: `Phiên bản: ${filters.version}` })
  if (filters.from || filters.to) {
    chips.push({ fields: ["from", "to"], label: `Ngày: ${filters.from || "…"} → ${filters.to || "…"}` })
  }
  if (filters.misaligned) chips.push({ fields: ["misaligned"], label: "Chỉ đánh giá lệch pha" })
  return chips
}
