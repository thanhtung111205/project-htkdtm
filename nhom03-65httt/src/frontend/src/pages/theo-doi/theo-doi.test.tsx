import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

import * as api from "@/services/api"
import * as mr from "@/services/mo-rong"
import TheoDoiPage from "./index"

vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }))

const follow: mr.FollowItem = {
  platform_name: "VUIHOC", min_severity: "trung_binh", metrics: [], note: null,
  created_at: "2026-11-29T00:00:00Z", updated_at: "2026-11-29T00:00:00Z", unseen_alerts: 2,
}
const alert: api.AlertItem = {
  alert_key: 7, detected_at: "2026-11-29T01:00:00Z", detected_date: "2026-11-29", platform_name: "VUIHOC",
  aspect_name: null, metric_name: "share_of_voice_drop", metric_value: 0.2, threshold: 0.1, severity: "cao",
  status: "moi", recommended_action: "So sánh với đối thủ cùng nhóm", responsible_department: "Marketing và Kinh doanh",
  notified: false,
}

describe("Trang Nền tảng theo dõi", () => {
  beforeEach(() => {
    vi.spyOn(api, "fetchPlatforms").mockResolvedValue([
      { id: "1", name: "VUIHOC", code: "VUIHOC", category: "domestic", groupName: "Trong nước" },
      { id: "2", name: "HOCMAI", code: "HOCMAI", category: "domestic", groupName: "Trong nước" },
    ] as api.PlatformItem[])
    vi.spyOn(mr, "fetchFollows").mockResolvedValue([follow])
    vi.spyOn(mr, "fetchMyAlerts").mockResolvedValue({ total: 1, unseen: 2, data: [alert] })
  })

  it("hiện danh sách theo dõi, số chưa xem và hộp cảnh báo riêng", async () => {
    render(<TheoDoiPage />)
    expect(await screen.findByText("2 mới")).toBeInTheDocument()
    expect(screen.getByText(/Mất tỷ trọng/, { selector: "span" })).toBeInTheDocument()
    expect(screen.getByText("So sánh với đối thủ cùng nhóm")).toBeInTheDocument()
  })

  it("chỉ cho chọn nền tảng chưa theo dõi và gọi API thêm", async () => {
    const add = vi.spyOn(mr, "addFollow").mockResolvedValue({ ...follow, platform_name: "HOCMAI" })
    render(<TheoDoiPage />)
    const select = await screen.findByLabelText("Chọn nền tảng")
    await screen.findByText("2 mới")
    const options = within(select).getAllByRole("option").map((o) => o.textContent)
    expect(options).toEqual(["-- chọn --", "HOCMAI"])
    const user = userEvent.setup()
    await user.selectOptions(select, "HOCMAI")
    await user.selectOptions(screen.getByLabelText("Mức độ tối thiểu"), "cao")
    await user.click(screen.getByRole("button", { name: /Theo dõi/ }))
    expect(add).toHaveBeenCalledWith({ platform_name: "HOCMAI", min_severity: "cao", metrics: [] })
  })

  it("bật một loại chỉ số thì gọi PATCH với danh sách mới; bỏ theo dõi gọi DELETE", async () => {
    const update = vi.spyOn(mr, "updateFollow").mockResolvedValue({ ...follow, metrics: ["negative_rate_2w"] })
    const remove = vi.spyOn(mr, "removeFollow").mockResolvedValue(undefined)
    render(<TheoDoiPage />)
    const user = userEvent.setup()
    await user.click(await screen.findByRole("button", { name: "Tỷ lệ tiêu cực 2 tuần" }))
    expect(update).toHaveBeenCalledWith("VUIHOC", { metrics: ["negative_rate_2w"] })
    await user.click(screen.getByRole("button", { name: "Bỏ theo dõi VUIHOC" }))
    expect(remove).toHaveBeenCalledWith("VUIHOC")
  })
})
