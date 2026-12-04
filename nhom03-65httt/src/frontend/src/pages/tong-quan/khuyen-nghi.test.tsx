import { render, screen } from "@testing-library/react"
import { beforeEach, describe, expect, it, vi } from "vitest"

import * as api from "@/services/khuyen-nghi"
import KhuyenNghiPanel from "./KhuyenNghiPanel"

const item: api.Recommendation = {
  recommendation_key: 1, platform: "Quizlet", platform_group: "quoc_te", period: "2026-10-01", aspect_name: "Tổng thể",
  source: "alert_n4", insight: "Quizlet mất tỷ trọng", evidence: {}, action: "So sánh với đối thủ",
  department: "Marketing và Kinh doanh", impact: "trung_binh", urgency: "cao", confidence: 0.8, priority: 43.9,
}

describe("Ô khuyến nghị ở Tổng quan (D10)", () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    vi.spyOn(api, "fetchFeedbackSummary").mockResolvedValue({ total: 4, agree: 3, agree_rate: 0.75 })
  })

  it("hiện khuyến nghị thật kèm nguồn, bộ phận, điểm và tỷ lệ đồng ý", async () => {
    vi.spyOn(api, "fetchRecommendations").mockResolvedValue({ total: 1, data: [item] })
    render(<KhuyenNghiPanel />)
    expect(await screen.findByText("Quizlet mất tỷ trọng")).toBeInTheDocument()
    expect(screen.getByText(/Cảnh báo · Marketing và Kinh doanh · điểm ưu tiên 43,9/)).toBeInTheDocument()
    expect(await screen.findByText(/75,0% \(4 phản hồi\)/)).toBeInTheDocument()
    expect(screen.queryByText(/Minh họa/)).not.toBeInTheDocument()
  })

  it("trạng thái rỗng và lỗi", async () => {
    vi.spyOn(api, "fetchRecommendations").mockResolvedValueOnce({ total: 0, data: [] })
    const first = render(<KhuyenNghiPanel />)
    expect(await screen.findByText(/Chưa có khuyến nghị/)).toBeInTheDocument()
    first.unmount()
    vi.spyOn(api, "fetchRecommendations").mockRejectedValue(new Error("API lỗi"))
    render(<KhuyenNghiPanel />)
    expect(await screen.findByRole("alert")).toHaveTextContent("API lỗi")
  })
})
