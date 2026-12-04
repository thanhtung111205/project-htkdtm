import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

import * as quanTam from "@/services/quan-tam"
import QuanTamPanel from "./QuanTamPanel"

class ResizeObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}

const base: quanTam.InterestResponse = {
  platform: "ELSA Speak",
  trends_available: true,
  wiki_available: true,
  trends_note: "Google Trends quy về thang chung với nền tảng mốc DUOLINGO.",
  wiki_message: null,
  data: [
    { month: "2026-10-01", trends: 2, trends_is_partial: false, wiki_views: 65, reviews: 150, sentiment_index: 22 },
    { month: "2026-11-01", trends: 2, trends_is_partial: false, wiki_views: 73, reviews: 135, sentiment_index: 40 },
    { month: "2026-12-01", trends: 2, trends_is_partial: true, wiki_views: null, reviews: 8, sentiment_index: null },
  ],
}

describe("Mức quan tâm cạnh Sentiment Index (X6)", () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    vi.stubGlobal("ResizeObserver", ResizeObserverStub)
  })

  it("vẽ biểu đồ hai trục, ghi chú thang chung và báo tháng Trends dở dang", async () => {
    vi.spyOn(quanTam, "fetchInterest").mockResolvedValue(base)
    render(<QuanTamPanel platform="ELSA Speak" />)
    expect(await screen.findByRole("img", { name: /Sentiment Index và Google Trends/ })).toBeInTheDocument()
    expect(screen.getByText(/mốc DUOLINGO/)).toBeInTheDocument()
    expect(screen.getByText(/Tháng 2026-12 chưa đủ tháng/)).toBeInTheDocument()
    expect(quanTam.fetchInterest).toHaveBeenCalledWith("ELSA Speak", 36)
  })

  it("giải thích khi mức Trends quá nhỏ so với nền tảng mốc nên đường gần như phẳng", async () => {
    vi.spyOn(quanTam, "fetchInterest").mockResolvedValue(base)
    render(<QuanTamPanel platform="ELSA Speak" />)
    expect(await screen.findByText(/gần như phẳng/)).toBeInTheDocument()
  })

  it("không hiện giải thích đó khi mức Trends đủ lớn", async () => {
    vi.spyOn(quanTam, "fetchInterest").mockResolvedValue({
      ...base,
      data: base.data.map((p) => ({ ...p, trends: 55 })),
    })
    render(<QuanTamPanel platform="ELSA Speak" />)
    await screen.findByRole("img")
    expect(screen.queryByText(/gần như phẳng/)).not.toBeInTheDocument()
  })

  it("chuyển sang Wikipedia khi nền tảng có bài", async () => {
    vi.spyOn(quanTam, "fetchInterest").mockResolvedValue(base)
    render(<QuanTamPanel platform="ELSA Speak" />)
    await screen.findByRole("img")
    await userEvent.click(screen.getByRole("button", { name: "Wikipedia" }))
    expect(screen.getByRole("img", { name: /Wikipedia/ })).toBeInTheDocument()
    expect(screen.getByText(/Trục phải: Lượt xem/)).toBeInTheDocument()
  })

  it("nền tảng không có Wikipedia: khóa nút, không vẽ số 0", async () => {
    vi.spyOn(quanTam, "fetchInterest").mockResolvedValue({
      ...base,
      platform: "VUIHOC",
      wiki_available: false,
      wiki_message: "Nền tảng này không có bài viết riêng trên Wikipedia nên không có lượt xem.",
      data: base.data.map((p) => ({ ...p, wiki_views: null })),
    })
    render(<QuanTamPanel platform="VUIHOC" />)
    await screen.findByRole("img")
    const wikiButton = screen.getByRole("button", { name: "Wikipedia" })
    expect(wikiButton).toBeDisabled()
    expect(wikiButton).toHaveAttribute("title", expect.stringContaining("không có bài viết riêng"))
  })

  it("báo lỗi khi API lỗi", async () => {
    vi.spyOn(quanTam, "fetchInterest").mockRejectedValue(new Error("Không kết nối được CSDL"))
    render(<QuanTamPanel platform="ELSA Speak" />)
    expect(await screen.findByRole("alert")).toHaveTextContent("Không kết nối được CSDL")
  })

  it("trạng thái rỗng khi chưa có dữ liệu Trends", async () => {
    vi.spyOn(quanTam, "fetchInterest").mockResolvedValue({ ...base, trends_available: false, data: [] })
    render(<QuanTamPanel platform="ELSA Speak" />)
    expect(await screen.findByText(/Chưa có dữ liệu Google Trends/)).toBeInTheDocument()
  })

  it("chưa chọn nền tảng thì không gọi API", () => {
    const spy = vi.spyOn(quanTam, "fetchInterest").mockResolvedValue(base)
    const { container } = render(<QuanTamPanel platform="" />)
    expect(container).toBeEmptyDOMElement()
    expect(spy).not.toHaveBeenCalled()
  })
})
