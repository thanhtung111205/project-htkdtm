/**
 * Hàm gia hạn guest token cho Superset Embedded SDK.
 *
 * SDK tự gọi hàm này theo hẹn giờ khi token sắp hết hạn, ngoài mọi try/catch của trang. Nếu hàm ném lỗi
 * (API tắt, mất mạng, phiên đăng nhập hết hạn), lỗi thành "unhandled rejection" và vòng gia hạn của SDK dừng hẳn.
 * Vì vậy hàm KHÔNG BAO GIỜ ném: khi lỗi thì báo cho trang (onFail) và trả lại token cũ. Token cũ đã hết hạn nên SDK
 * hẹn gọi lại sau khoảng chờ tối thiểu, tức là tự thử lại; lần gọi thành công tiếp theo báo onOk để trang ẩn thông báo.
 */
export function makeGuestTokenRefresher(
  fetchToken: () => Promise<{ token: string }>,
  initialToken: string,
  callbacks: { onFail: (error: unknown) => void; onOk: () => void },
): () => Promise<string> {
  let lastToken = initialToken
  return async () => {
    try {
      const next = await fetchToken()
      lastToken = next.token
      callbacks.onOk()
      return lastToken
    } catch (error) {
      callbacks.onFail(error)
      return lastToken
    }
  }
}
