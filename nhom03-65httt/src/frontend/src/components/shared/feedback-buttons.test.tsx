import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

import * as api from "@/services/khuyen-nghi"
import FeedbackButtons from "./FeedbackButtons"

describe("Phản hồi nhãn AI (X2)", () => {
  beforeEach(() => vi.restoreAllMocks())
  const up = () => screen.getByRole("button", { name: "Đồng ý với nhãn Tiêu cực" })
  const down = () => screen.getByRole("button", { name: "Không đồng ý với nhãn Tiêu cực" })

  it("bấm thì đổi trạng thái và gửi đúng nội dung", async () => {
    const send = vi.spyOn(api, "sendFeedback").mockResolvedValue({ review_key: 7, label_type: "sentiment", label_value: "Tiêu cực", agree: false })
    render(<FeedbackButtons reviewKey={7} labelType="sentiment" labelValue="Tiêu cực" />)
    await userEvent.click(down())
    expect(down()).toHaveAttribute("aria-pressed", "true")
    expect(send).toHaveBeenCalledWith({ review_key: 7, label_type: "sentiment", label_value: "Tiêu cực", agree: false })
  })

  it("ghi lỗi thì trả về trạng thái cũ", async () => {
    vi.spyOn(api, "sendFeedback").mockRejectedValue(new Error("mất mạng"))
    render(<FeedbackButtons reviewKey={7} labelType="sentiment" labelValue="Tiêu cực" initial={true} />)
    await userEvent.click(down())
    expect(up()).toHaveAttribute("aria-pressed", "true")
    expect(down()).toHaveAttribute("aria-pressed", "false")
  })
})
