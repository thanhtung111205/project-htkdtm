import { render, screen } from "@testing-library/react"
import { beforeEach, describe, expect, it, vi } from "vitest"

import * as api from "@/services/api"
import KhiaCanhPage, { buildAspectMatrix } from "./index"

// Khung thử mô hình gọi API riêng; ở đây chỉ kiểm phần dữ liệu khía cạnh nên thay bằng thẻ rỗng.
vi.mock("@/components/shared/TrialAnalysis", () => ({ TrialAnalysis: () => <div /> }))

const rows: api.AspectCountItem[] = [
  { platform_name: "ELSA Speak", platform_group: "trong_nuoc", aspect_name: "Technical", sentiment_label: "tich_cuc", count: 30 },
  { platform_name: "ELSA Speak", platform_group: "trong_nuoc", aspect_name: "Technical", sentiment_label: "tieu_cuc", count: 10 },
  { platform_name: "ELSA Speak", platform_group: "trong_nuoc", aspect_name: "Technical", sentiment_label: "trung_tinh", count: 5 },
  { platform_name: "ELSA Speak", platform_group: "trong_nuoc", aspect_name: "Pricing", sentiment_label: "tieu_cuc", count: 3 },
  { platform_name: "DUOLINGO", platform_group: "quoc_te", aspect_name: "Technical", sentiment_label: "tieu_cuc", count: 25 },
  { platform_name: "DUOLINGO", platform_group: "quoc_te", aspect_name: "Other", sentiment_label: "tieu_cuc", count: 99 },
]

describe("buildAspectMatrix", () => {
  it("tính điểm = tích cực / (tích cực + tiêu cực), bỏ khía cạnh Other", () => {
    const m = buildAspectMatrix(rows)
    expect(m.cells.get("ELSA Speak|Technical")).toMatchObject({ positive: 30, negative: 10, neutral: 5, total: 45, score: 75 })
    expect(m.cells.get("DUOLINGO|Technical")?.score).toBe(0)
    expect(m.cells.has("DUOLINGO|Other")).toBe(false)
    expect(m.platforms.map(([name]) => name)).toEqual(["DUOLINGO", "ELSA Speak"])
  })

  it("ô dưới 20 lượt nhắc không có điểm (tránh kết luận từ mẫu nhỏ)", () => {
    expect(buildAspectMatrix(rows).cells.get("ELSA Speak|Pricing")?.score).toBeNull()
  })
})

describe("Trang Khía cạnh", () => {
  beforeEach(() => {
    vi.spyOn(api, "fetchReviews").mockResolvedValue({ total: 0, page: 1, page_size: 3, total_pages: 0, items: [] })
  })

  it("hiện bản đồ nhiệt từ API, không còn nhãn dữ liệu minh họa", async () => {
    vi.spyOn(api, "fetchKpiAspects").mockResolvedValue({ status: "ok", message: null, filters: {}, data: rows })
    render(<KhiaCanhPage />)
    expect(await screen.findByTestId("o-ELSA Speak-Technical")).toHaveTextContent("75")
    expect(screen.getByTestId("o-ELSA Speak-Pricing")).toHaveTextContent("–")
    expect(screen.queryByText(/minh họa/i)).not.toBeInTheDocument()
  })

  it("hướng dẫn chạy M2 khi kho chưa có dữ liệu khía cạnh", async () => {
    vi.spyOn(api, "fetchKpiAspects").mockResolvedValue({
      status: "khong_co_du_lieu", message: "Chưa có dữ liệu khía cạnh", filters: {}, data: [],
    })
    render(<KhiaCanhPage />)
    expect(await screen.findByText(/score_aspects.py/)).toBeInTheDocument()
  })
})
