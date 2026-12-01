import { describe, expect, it, vi } from "vitest"

import { makeGuestTokenRefresher } from "./guest-token"

describe("makeGuestTokenRefresher", () => {
  it("trả token mới và báo onOk khi API trả về bình thường", async () => {
    const onOk = vi.fn()
    const onFail = vi.fn()
    const refresh = makeGuestTokenRefresher(async () => ({ token: "moi" }), "cu", { onOk, onFail })

    await expect(refresh()).resolves.toBe("moi")
    expect(onOk).toHaveBeenCalledTimes(1)
    expect(onFail).not.toHaveBeenCalled()
  })

  it("không ném lỗi khi API lỗi: trả token gần nhất và báo onFail", async () => {
    const onOk = vi.fn()
    const onFail = vi.fn()
    const loi = new Error("API tắt")
    const refresh = makeGuestTokenRefresher(() => Promise.reject(loi), "cu", { onOk, onFail })

    await expect(refresh()).resolves.toBe("cu")
    expect(onFail).toHaveBeenCalledWith(loi)
    expect(onOk).not.toHaveBeenCalled()
  })

  it("tự phục hồi: lỗi một lần rồi lần sau lấy được token mới", async () => {
    const onOk = vi.fn()
    const onFail = vi.fn()
    const fetchToken = vi
      .fn<() => Promise<{ token: string }>>()
      .mockResolvedValueOnce({ token: "t1" })
      .mockRejectedValueOnce(new Error("mất mạng"))
      .mockResolvedValueOnce({ token: "t2" })
    const refresh = makeGuestTokenRefresher(fetchToken, "t0", { onOk, onFail })

    await expect(refresh()).resolves.toBe("t1")
    await expect(refresh()).resolves.toBe("t1")
    await expect(refresh()).resolves.toBe("t2")
    expect(onFail).toHaveBeenCalledTimes(1)
    expect(onOk).toHaveBeenCalledTimes(2)
  })
})
