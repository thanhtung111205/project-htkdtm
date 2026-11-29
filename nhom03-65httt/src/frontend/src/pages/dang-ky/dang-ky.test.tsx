import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { MemoryRouter } from "react-router-dom"
import { describe, expect, it, vi } from "vitest"

import DangKyPage, { validateRegister } from "./index"
import * as api from "@/services/mo-rong"

const ok = { username: "nguyen.van.a", password: "MatKhau123", confirm: "MatKhau123", email: "" }

describe("validateRegister", () => {
  it("chấp nhận thông tin hợp lệ", () => {
    expect(validateRegister(ok)).toBeNull()
  })

  it.each([
    [{ ...ok, username: "ab" }, "Tên đăng nhập"],
    [{ ...ok, username: "Nguyễn" }, "Tên đăng nhập"],
    [{ ...ok, password: "abcdefgh", confirm: "abcdefgh" }, "có cả chữ và số"],
    [{ ...ok, password: "abc12", confirm: "abc12" }, "ít nhất 8"],
    [{ ...ok, confirm: "KhacNhau1" }, "không khớp"],
    [{ ...ok, email: "sai-email" }, "Email"],
  ])("báo lỗi %#", (form, message) => {
    expect(validateRegister(form)).toContain(message)
  })
})

function renderPage() {
  return render(
    <MemoryRouter>
      <DangKyPage />
    </MemoryRouter>
  )
}

describe("Trang đăng ký", () => {
  it("không gọi API khi mật khẩu nhập lại không khớp", async () => {
    const spy = vi.spyOn(api, "registerAccount")
    renderPage()
    const user = userEvent.setup()
    await user.type(screen.getByLabelText("Tên đăng nhập"), "nguyen.van.a")
    await user.type(screen.getByLabelText("Mật khẩu"), "MatKhau123")
    await user.type(screen.getByLabelText("Nhập lại mật khẩu"), "MatKhau999")
    await user.click(screen.getByRole("button", { name: /Đăng ký/ }))
    expect(await screen.findByRole("alert")).toHaveTextContent("không khớp")
    expect(spy).not.toHaveBeenCalled()
  })

  it("gửi tên đăng nhập chữ thường và báo thành công", async () => {
    const spy = vi.spyOn(api, "registerAccount").mockResolvedValue({
      user_id: 1, username: "nguyen.van.a", full_name: null, email: null, role: "viewer",
      is_active: true, created_at: "2026-11-29T00:00:00Z", last_login_at: null,
    })
    renderPage()
    const user = userEvent.setup()
    await user.type(screen.getByLabelText("Tên đăng nhập"), "Nguyen.Van.A")
    await user.type(screen.getByLabelText("Mật khẩu"), "MatKhau123")
    await user.type(screen.getByLabelText("Nhập lại mật khẩu"), "MatKhau123")
    await user.click(screen.getByRole("button", { name: /Đăng ký/ }))
    expect(await screen.findByRole("status")).toHaveTextContent("nguyen.van.a")
    expect(spy).toHaveBeenCalledWith(expect.objectContaining({ username: "nguyen.van.a", password: "MatKhau123" }))
  })

  it("hiện lỗi từ máy chủ (tên đã dùng)", async () => {
    vi.spyOn(api, "registerAccount").mockRejectedValue(new Error("Tên đăng nhập đã được sử dụng"))
    renderPage()
    const user = userEvent.setup()
    await user.type(screen.getByLabelText("Tên đăng nhập"), "da_co")
    await user.type(screen.getByLabelText("Mật khẩu"), "MatKhau123")
    await user.type(screen.getByLabelText("Nhập lại mật khẩu"), "MatKhau123")
    await user.click(screen.getByRole("button", { name: /Đăng ký/ }))
    expect(await screen.findByRole("alert")).toHaveTextContent("đã được sử dụng")
  })
})
