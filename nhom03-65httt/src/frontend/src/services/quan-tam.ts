/**
 * API mức quan tâm (X6): Google Trends và Wikipedia đặt cạnh Sentiment Index theo tháng.
 * Tách khỏi api.ts để không sửa chung một tệp với các việc khác.
 */
import { fetchApi } from "./api"

export interface InterestPoint {
  month: string
  /** Chỉ số Google Trends quy về thang chung (nền tảng mốc DUOLINGO); null khi không có. */
  trends: number | null
  /** Tháng đang chạy: dữ liệu Trends chưa đủ tháng. */
  trends_is_partial: boolean
  /** Tổng lượt xem Wikipedia; null khi nền tảng không có bài riêng hoặc tháng chưa có. */
  wiki_views: number | null
  reviews: number | null
  /** Null khi tháng có dưới 30 đánh giá mới. */
  sentiment_index: number | null
}

export interface InterestResponse {
  platform: string
  trends_available: boolean
  wiki_available: boolean
  trends_note: string
  wiki_message: string | null
  data: InterestPoint[]
}

/** GET /api/v1/interest?platform={platform}&months={months} */
export async function fetchInterest(platform: string, months: number = 36): Promise<InterestResponse> {
  const query = new URLSearchParams({ platform, months: String(months) })
  return fetchApi<InterestResponse>(`/interest?${query.toString()}`)
}
