import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import * as mr from "@/services/mo-rong"
import NhatKyTab from "./NhatKyTab"

vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }))

describe("Tab Nhật ký (A2)", () => {
  it("hiện số ngày tự chạy liên tiếp và mở được chi tiết từng bước", async () => {
    vi.spyOn(mr, "fetchEtlRuns").mockResolvedValue({
      total: 1,
      data: [{
        run_id: "abc123", started_at: "2026-11-29T02:00:00Z", finished_at: "2026-11-29T02:05:00Z", status: "partial", rows_inserted: 42,
        steps: [
          { step: "collect", status: "success", started_at: "2026-11-29T02:00:00Z", finished_at: null, rows_read: 18, rows_inserted: null, rows_dropped: 0, error_message: null },
          { step: "score", status: "failed", started_at: "2026-11-29T02:04:00Z", finished_at: null, rows_read: null, rows_inserted: null, rows_dropped: null, error_message: "thiếu torch" },
        ],
      }],
    })
    vi.spyOn(mr, "fetchEtlSummary").mockResolvedValue({
      days: [{ day: "2026-11-29", runs: 2, success: 1, failed: 1, rows_inserted: 42 }],
      consecutive_days: 5, last_run_at: "2026-11-29T02:00:00Z", last_status: "partial",
    })
    vi.spyOn(mr, "fetchDataQuality").mockResolvedValue({
      run_id: "abc123",
      data: [{ checked_at: "2026-11-29T02:06:00Z", run_id: "abc123", source_name: null, check_type: "trung_noi_dung",
               rows_checked: 1000, rows_failed: 25, fail_rate: 0.025, details: null }],
    })
    render(<NhatKyTab />)
    expect(await screen.findByText(/Tự chạy 5 ngày liên tiếp/)).toBeInTheDocument()
    expect(screen.getByText("2,5%")).toBeInTheDocument()
    expect(screen.queryByText("thiếu torch")).not.toBeInTheDocument()
    await userEvent.setup().click(screen.getByRole("button", { expanded: false }))
    expect(screen.getByText("thiếu torch")).toBeInTheDocument()
    expect(screen.getByText("Chấm M1")).toBeInTheDocument()
  })

  it("báo lỗi rõ ràng khi API lỗi", async () => {
    vi.spyOn(mr, "fetchEtlRuns").mockRejectedValue(new Error("Yêu cầu quyền Quản trị viên (Admin)"))
    vi.spyOn(mr, "fetchEtlSummary").mockResolvedValue({ days: [], consecutive_days: 0, last_run_at: null, last_status: null })
    vi.spyOn(mr, "fetchDataQuality").mockResolvedValue({ run_id: null, data: [] })
    render(<NhatKyTab />)
    expect(await screen.findByRole("alert")).toHaveTextContent("Quản trị viên")
  })
})

