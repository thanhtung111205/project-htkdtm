import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import ExportPdfButton from "./ExportPdfButton"

describe("Nút xuất PDF (X7)", () => {
  it("mở hộp thoại in với tên tệp có ngày rồi trả lại tiêu đề cũ", async () => {
    document.title = "EduVision"
    let titleWhilePrinting = ""
    const print = vi.fn(() => {
      titleWhilePrinting = document.title
    })
    vi.stubGlobal("print", print)
    render(<ExportPdfButton title="Tổng quan" />)
    await userEvent.click(screen.getByRole("button", { name: /Xuất PDF/ }))
    expect(print).toHaveBeenCalledOnce()
    expect(titleWhilePrinting).toMatch(/^Tổng quan \d{4}-\d{2}-\d{2}$/)
    expect(document.title).toBe("EduVision")
  })
})
