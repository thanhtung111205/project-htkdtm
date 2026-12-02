import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import * as mr from "@/services/mo-rong"
import NguonDuLieuTab from "./NguonDuLieuTab"
import NhatKyTab from "./NhatKyTab"
import { validateEvent } from "./SuKienTab"

vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }))

const sourceRow = (platform_id: string, source: mr.SourceName, enabled = true, records = 100): mr.SourceRow => ({
  platform_id, platform_group: "trong_nuoc", source, enabled, records, latest_date: "2026-11-28", updated_at: null, updated_by: null,
})

describe("Tab Nguồn dữ liệu (A3)", () => {
  it("hiện số bản ghi, tổng theo nguồn và tắt được một nguồn", async () => {
    vi.spyOn(mr, "fetchSources").mockResolvedValue({
      data: [sourceRow("ELSA Speak", "google_play", true, 1200), sourceRow("ELSA Speak", "youtube", true, 300),
             sourceRow("HOCMAI", "google_play", false, 800)],
      last_collect_at: "2026-11-29T02:00:00Z", last_collect_status: "success", settings_available: true,
    })
    const toggle = vi.spyOn(mr, "toggleSource").mockResolvedValue(sourceRow("ELSA Speak", "youtube", false))
    render(<NguonDuLieuTab />)
    const sw = await screen.findByRole("switch", { name: "YouTube của ELSA Speak" })
    expect(sw).toHaveAttribute("aria-checked", "true")
    expect(screen.getByRole("switch", { name: "Google Play của HOCMAI" })).toHaveAttribute("aria-checked", "false")
    expect(screen.getByText("2.000")).toBeInTheDocument() // tổng Google Play 1.200 + 800
    await userEvent.setup().click(sw)
    expect(toggle).toHaveBeenCalledWith("ELSA Speak", "youtube", false)
  })

  it("khóa công tắc khi CSDL chưa có migration 0009", async () => {
    vi.spyOn(mr, "fetchSources").mockResolvedValue({
      data: [sourceRow("ELSA Speak", "google_play")], last_collect_at: null, last_collect_status: null, settings_available: false,
    })
    render(<NguonDuLieuTab />)
    expect(await screen.findByRole("switch", { name: "Google Play của ELSA Speak" })).toBeDisabled()
    expect(screen.getByText(/migration 0009/)).toBeInTheDocument()
  })
})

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

describe("validateEvent", () => {
  const base: mr.EventBody = { event_type: "su_co", start_date: "2026-11-20", end_date: null, description: "Sập máy chủ",
                               platform_name: null, needs_review: false }
  it("chấp nhận sự kiện hợp lệ và báo lỗi ngày, mô tả", () => {
    expect(validateEvent(base)).toBeNull()
    expect(validateEvent({ ...base, start_date: "" })).toContain("ngày bắt đầu")
    expect(validateEvent({ ...base, end_date: "2026-11-01" })).toContain("sau hoặc bằng")
    expect(validateEvent({ ...base, description: "a" })).toContain("Mô tả")
  })
})
