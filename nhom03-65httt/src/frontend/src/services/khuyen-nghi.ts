/** API khuyến nghị tự sinh (D10) và phản hồi nhãn AI (X2). */
import { fetchApi } from "./api"

export interface Recommendation {
  recommendation_key: number
  platform: string
  platform_group: string
  period: string
  aspect_name: string
  source: "alert_n4" | "forecast_m3" | "aspect_m2" | string
  insight: string
  evidence: Record<string, unknown>
  action: string
  department: string | null
  impact: string | null
  urgency: string | null
  confidence: number | null
  priority: number | null
}

export const fetchRecommendations = (limit = 5) =>
  fetchApi<{ total: number; data: Recommendation[] }>(`/recommendations?limit=${limit}`)

export type LabelType = "sentiment" | "aspect"

export interface Feedback {
  review_key: number
  label_type: LabelType
  label_value: string
  agree: boolean
}

export const sendFeedback = (body: Feedback) =>
  fetchApi<Feedback>("/feedback", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })

export const fetchMyFeedback = (keys: number[]) =>
  fetchApi<Feedback[]>(`/feedback/mine?${keys.map((k) => `review_key=${k}`).join("&")}`)

export const fetchFeedbackSummary = () =>
  fetchApi<{ total: number; agree: number; agree_rate: number | null }>("/feedback/summary")
