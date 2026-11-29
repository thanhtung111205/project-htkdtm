import { render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import { ResultTable } from "@/pages/tro-ly"
import * as mr from "@/services/mo-rong"
import { InsightsPanel } from "./InsightsPanel"

describe("InsightsPanel", () => {
  it("xếp khuyến nghị khẩn lên đầu và hiện hành động kèm bộ phận", async () => {
    vi.spyOn(mr, "fetchInsights").mockResolvedValue({
      month: "2026-10-01",
      data: [
        { key: "a", title: "Theo dõi lệch pha", finding: "5% lệch pha", action: "Đọc đánh giá", department: "Product Manager", severity: "info" },
        { key: "b", title: "VUIHOC giảm mạnh", finding: "giảm 22 điểm", action: "Phản hồi trong 48 giờ", department: "Customer Success", severity: "critical" },
      ],
    })
    render(<InsightsPanel />)
    const titles = await screen.findAllByText(/Theo dõi lệch pha|VUIHOC giảm mạnh/)
    expect(titles.map((t) => t.textContent)).toEqual(["VUIHOC giảm mạnh", "Theo dõi lệch pha"])
    expect(screen.getByText("Khẩn")).toBeInTheDocument()
    expect(screen.getByText(/tháng 10\/2026/)).toBeInTheDocument()
    expect(screen.getByText("(Customer Success)")).toBeInTheDocument()
  })
})

describe("ResultTable (chatbot tầng 2)", () => {
  it("hiện tối đa 10 dòng và định dạng số kiểu Việt Nam", () => {
    const rows = Array.from({ length: 12 }, (_, i) => ({ nen_tang: `NT${i}`, so_danh_gia: 1000 + i }))
    render(<ResultTable rows={rows} />)
    expect(screen.getAllByRole("row")).toHaveLength(11) // 1 tiêu đề + 10 dòng
    expect(screen.getByText("1.000")).toBeInTheDocument()
    expect(screen.getByText(/2 dòng nữa/)).toBeInTheDocument()
  })

  it("không vẽ gì khi kết quả rỗng", () => {
    const { container } = render(<ResultTable rows={[]} />)
    expect(container).toBeEmptyDOMElement()
  })
})
