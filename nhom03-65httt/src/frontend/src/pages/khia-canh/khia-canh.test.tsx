import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

import * as api from "@/services/api"
import KhiaCanhPage from "./index"

describe("Trang Phân tích khía cạnh (D3)", () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    vi.spyOn(api, "fetchPlatforms").mockResolvedValue([
      { id: "1", name: "ELSA Speak", code: "ELSA Speak", category: "domestic", groupName: "Trong nước" },
      { id: "2", name: "DUOLINGO", code: "DUOLINGO", category: "international", groupName: "Quốc tế" },
    ])
  })

  it("hiện bản đồ điểm khía cạnh, cơ cấu cảm xúc và trích đoạn khi có dữ liệu thật", async () => {
    vi.spyOn(api, "fetchKpiAspects").mockResolvedValue({
      status: "ok",
      message: null,
      filters: {},
      data: [
        { platform_name: "ELSA Speak", platform_group: "trong_nuoc", aspect_name: "Technical", sentiment_label: "tich_cuc", count: 80 },
        { platform_name: "ELSA Speak", platform_group: "trong_nuoc", aspect_name: "Technical", sentiment_label: "tieu_cuc", count: 20 },
        { platform_name: "DUOLINGO", platform_group: "quoc_te", aspect_name: "Pricing", sentiment_label: "trung_tinh", count: 10 },
      ],
    })
    vi.spyOn(api, "fetchReviews").mockResolvedValue({
      total: 1,
      page: 1,
      page_size: 15,
      total_pages: 1,
      items: [
        {
          review_key: 101,
          review_id: "r101",
          platform: "ELSA Speak",
          source: "Google Play",
          rating: 5,
          created_at: "2026-11-28",
          text: "Phát âm chuẩn và bài học dễ hiểu",
          sentiment: "Tích cực",
          sentiment_score: 0.95,
          aspect: "Academic",
          aspects: ["Academic"],
          misaligned: false,
        },
      ],
    })

    render(<KhiaCanhPage />)
    expect(await screen.findByText("Bản đồ cảm xúc theo khía cạnh")).toBeInTheDocument()
    // ELSA Technical: 80 pos, 20 neg -> SI = 60 -> (50 + 60/2) = 80
    expect(screen.getByText("80")).toBeInTheDocument()
    expect(screen.getByText(/80% tích cực · 20% tiêu cực/)).toBeInTheDocument()
    expect(await screen.findByText(/Phát âm chuẩn và bài học dễ hiểu/)).toBeInTheDocument()
    expect(screen.queryByText(/Dữ liệu minh họa/)).not.toBeInTheDocument()
  })

  it("hiện trạng thái rỗng rõ ràng khi dw.fact_review_aspect chưa có dữ liệu", async () => {
    vi.spyOn(api, "fetchKpiAspects").mockResolvedValue({
      status: "khong_co_du_lieu",
      message: "Chưa có dữ liệu khía cạnh; dw.fact_review_aspect hiện có 0 dòng do mô hình M2 chưa chạy",
      filters: {},
      data: [],
    })

    render(<KhiaCanhPage />)
    expect(await screen.findByText("Chưa có dữ liệu khía cạnh")).toBeInTheDocument()
    expect(screen.getByText(/dw\.fact_review_aspect hiện có 0 dòng/)).toBeInTheDocument()
    expect(screen.queryByText("Bản đồ cảm xúc theo khía cạnh")).not.toBeInTheDocument()
  })

  it("hiện trạng thái lỗi và cho phép thử lại khi API thất bại", async () => {
    const spy = vi
      .spyOn(api, "fetchKpiAspects")
      .mockRejectedValueOnce(new Error("Mất kết nối máy chủ API"))
      .mockResolvedValueOnce({
        status: "khong_co_du_lieu",
        message: "Chưa có dữ liệu",
        filters: {},
        data: [],
      })

    render(<KhiaCanhPage />)
    expect(await screen.findByRole("alert")).toHaveTextContent("Mất kết nối máy chủ API")

    await userEvent.setup().click(screen.getByRole("button", { name: /Thử lại/ }))
    expect(spy).toHaveBeenCalledTimes(2)
    expect(await screen.findByText("Chưa có dữ liệu khía cạnh")).toBeInTheDocument()
  })
})
