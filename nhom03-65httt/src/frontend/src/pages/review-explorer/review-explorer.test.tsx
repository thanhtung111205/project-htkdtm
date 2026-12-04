import { render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { MemoryRouter, useLocation } from "react-router-dom"
import { beforeEach, describe, expect, it, vi } from "vitest"

import * as api from "@/services/api"
import ReviewExplorerPage from "./index"

const item = (over: Partial<api.ReviewItem> = {}): api.ReviewItem => ({
  review_key: 1,
  review_id: "r1",
  platform: "ELSA Speak",
  source: "Google Play",
  rating: 2,
  created_at: "2026-11-20",
  text: "Ứng dụng hay bị treo sau khi cập nhật",
  sentiment: "Tiêu cực",
  sentiment_score: -0.8,
  aspect: null,
  aspects: [],
  misaligned: false,
  app_version: "4.2.1",
  lang: "vi",
  ...over,
})

const page = (items: api.ReviewItem[], over: Partial<api.ReviewsResponse> = {}): api.ReviewsResponse => ({
  total: items.length,
  page: 1,
  page_size: 6,
  total_pages: 1,
  items,
  ...over,
})

function Where() {
  const loc = useLocation()
  return <div data-testid="where">{loc.search}</div>
}

function renderAt(url: string) {
  return render(
    <MemoryRouter initialEntries={[url]}>
      <ReviewExplorerPage />
      <Where />
    </MemoryRouter>
  )
}

describe("Review Explorer (D17)", () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    vi.spyOn(api, "fetchPlatforms").mockResolvedValue([
      { id: "1", name: "ELSA Speak", code: "ELSA Speak", category: "domestic", groupName: "Trong nước" },
      { id: "2", name: "DUOLINGO", code: "DUOLINGO", category: "international", groupName: "Quốc tế" },
    ])
    vi.spyOn(api, "fetchAspectList").mockResolvedValue([])
  })

  it("đọc tham số URL và gọi API với đúng bộ lọc (link từ dashboard)", async () => {
    const spy = vi.spyOn(api, "fetchReviews").mockResolvedValue(page([item()]))
    renderAt("/review-explorer?platform=ELSA%20Speak&version=4.2.1&lang=vi&aspect=Pricing")

    expect(await screen.findByText(/Ứng dụng hay bị treo/)).toBeInTheDocument()
    expect(spy).toHaveBeenCalledWith(
      expect.objectContaining({ platform: "ELSA Speak", version: "4.2.1", lang: "vi", aspect: "Pricing", page: 1, page_size: 6 })
    )
    const chips = screen.getByRole("list", { name: "Bộ lọc đang bật" })
    expect(within(chips).getByText("Phiên bản: 4.2.1")).toBeInTheDocument()
    expect(within(chips).getByText("Nền tảng: ELSA Speak")).toBeInTheDocument()
  })

  it("đổi bộ lọc gọi API đúng tham số, về trang 1 và ghi lên URL", async () => {
    const spy = vi.spyOn(api, "fetchReviews").mockResolvedValue(page([item()], { total: 30, total_pages: 5, page: 3 }))
    renderAt("/review-explorer?page=3")
    await screen.findByText(/Ứng dụng hay bị treo/)
    expect(spy).toHaveBeenLastCalledWith(expect.objectContaining({ page: 3 }))

    await userEvent.selectOptions(screen.getByLabelText("Số sao"), "2")

    await waitFor(() => expect(spy).toHaveBeenLastCalledWith(expect.objectContaining({ rating: 2, page: 1 })))
    expect(screen.getByTestId("where").textContent).toBe("?rating=2")
  })

  it("nút Xóa bộ lọc bỏ hết bộ lọc và URL", async () => {
    const spy = vi.spyOn(api, "fetchReviews").mockResolvedValue(page([item()]))
    renderAt("/review-explorer?platform=DUOLINGO&lang=other")
    await screen.findByText(/Ứng dụng hay bị treo/)

    await userEvent.click(screen.getByRole("button", { name: /Xóa bộ lọc/ }))

    await waitFor(() => expect(screen.getByTestId("where").textContent).toBe(""))
    const last = spy.mock.calls.at(-1)![0]!
    expect(last.platform).toBeUndefined()
    expect(last.lang).toBeUndefined()
  })

  it("bấm chip bỏ đúng một bộ lọc", async () => {
    vi.spyOn(api, "fetchReviews").mockResolvedValue(page([item()]))
    renderAt("/review-explorer?platform=DUOLINGO&lang=vi")
    await screen.findByText(/Ứng dụng hay bị treo/)

    await userEvent.click(screen.getByRole("button", { name: "Bỏ bộ lọc Ngôn ngữ: Tiếng Việt" }))

    await waitFor(() => expect(screen.getByTestId("where").textContent).toBe("?platform=DUOLINGO"))
  })

  it("mỗi dòng hiện nhãn cảm xúc, khía cạnh, phiên bản và ngày", async () => {
    vi.spyOn(api, "fetchReviews").mockResolvedValue(
      page([
        item({ aspects: ["Technical"], aspect: "Technical" }),
        item({ review_key: 2, review_id: "r2", app_version: "khong_ro", sentiment: null }),
      ])
    )
    renderAt("/review-explorer")
    await screen.findByText("r1")
    expect(screen.getByText("Tiêu cực", { selector: "td span" })).toBeInTheDocument()
    expect(screen.getByText("Technical", { selector: "td span" })).toBeInTheDocument()
    expect(screen.getByText("4.2.1", { selector: "td" })).toBeInTheDocument()
    expect(screen.getAllByText("2026-11-20").length).toBe(2)
    expect(screen.getByText("Không rõ")).toBeInTheDocument()
    expect(screen.getAllByText("Chưa gắn nhãn").length).toBeGreaterThan(0)
  })

  it("trạng thái đang tải hiện skeleton", async () => {
    vi.spyOn(api, "fetchReviews").mockReturnValue(new Promise(() => {}))
    renderAt("/review-explorer")
    expect(await screen.findByRole("status", { name: "Đang tải đánh giá" })).toBeInTheDocument()
  })

  it("trạng thái rỗng gợi ý bỏ bớt bộ lọc", async () => {
    vi.spyOn(api, "fetchReviews").mockResolvedValue(page([], { total: 0 }))
    renderAt("/review-explorer?version=0.0.0")
    expect(await screen.findByText("Không có đánh giá khớp bộ lọc")).toBeInTheDocument()
    expect(screen.getByText(/Thử bỏ bớt một vài bộ lọc/)).toBeInTheDocument()
  })

  it("trạng thái lỗi có nút Thử lại gọi API lần nữa", async () => {
    const spy = vi
      .spyOn(api, "fetchReviews")
      .mockRejectedValueOnce(new Error("Máy chủ không phản hồi"))
      .mockResolvedValue(page([item()]))
    renderAt("/review-explorer")
    expect(await screen.findByRole("alert")).toHaveTextContent("Máy chủ không phản hồi")

    await userEvent.click(screen.getByRole("button", { name: /Thử lại/ }))

    expect(await screen.findByText(/Ứng dụng hay bị treo/)).toBeInTheDocument()
    expect(spy).toHaveBeenCalledTimes(2)
  })

  it("ô khía cạnh dùng danh sách mặc định khi API khía cạnh lỗi", async () => {
    vi.spyOn(api, "fetchAspectList").mockRejectedValue(new Error("down"))
    vi.spyOn(api, "fetchReviews").mockResolvedValue(page([item()]))
    renderAt("/review-explorer")
    await screen.findByText(/Ứng dụng hay bị treo/)
    const select = screen.getByLabelText("Khía cạnh (M2)")
    const names = within(select)
      .getAllByRole("option")
      .map((o) => o.textContent)
    expect(names).toEqual(["Tất cả khía cạnh", "Technical", "Academic", "Customer Service", "Pricing", "Other"])
  })

  it("ô khía cạnh dùng danh sách từ API khi có dữ liệu", async () => {
    vi.spyOn(api, "fetchAspectList").mockResolvedValue(["Pricing", "Technical"])
    vi.spyOn(api, "fetchReviews").mockResolvedValue(page([item()]))
    renderAt("/review-explorer")
    await screen.findByText(/Ứng dụng hay bị treo/)
    const select = screen.getByLabelText("Khía cạnh (M2)")
    await waitFor(() =>
      expect(
        within(select)
          .getAllByRole("option")
          .map((o) => o.textContent)
      ).toEqual(["Tất cả khía cạnh", "Pricing", "Technical"])
    )
  })
})
