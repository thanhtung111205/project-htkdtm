/**
 * Gọi chatbot T6: POST /api/v1/chat (cần đăng nhập). Tách riêng khỏi api.ts để không sửa chung một tệp.
 */
const API_BASE_URL: string = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1"

export interface ChatChart {
  kind: "bar" | "line"
  title: string
  unit: string
  points: { label: string; value: number }[]
}

export interface ChatResponse {
  answer: string
  intent: string
  mode: string
  platforms: string[]
  period: string | null
  data: Record<string, unknown>[]
  suggestions: string[]
  /** Tầng 2 (D7): mô hình LLM đã trả lời, ví dụ "gemini:gemini-flash-latest"; null khi dùng tầng 1 */
  model?: string | null
  /** Tầng 2: các công cụ truy vấn kho LLM đã gọi */
  tools_used?: string[]
  /** Lý do dùng tầng 1 thay vì LLM (chưa có khóa, LLM quá tải, số không có nguồn...) */
  fallback_reason?: string | null
  /** Câu SQL chỉ đọc do AI viết đã chạy (Text-to-SQL); null khi chỉ dùng công cụ có sẵn */
  sql?: string | null
  /** Biểu đồ đi kèm câu trả lời (xếp hạng, xu hướng theo tháng, chủ đề M4); null nếu không hợp vẽ */
  chart?: ChatChart | null
}

/** Dòng nguồn dưới câu trả lời: tầng nào trả lời, mô hình nào, đã gọi công cụ nào. */
export function describeSource(result: Pick<ChatResponse, "mode" | "model" | "tools_used">): string {
  if (result.mode === "agent_llm" && result.model) {
    const provider = result.model.split(":")[0]
    const name = provider === "gemini" ? "Gemini" : provider === "groq" ? "Groq" : provider === "openrouter" ? "OpenRouter" : provider
    const tools = result.tools_used?.length ? `, công cụ: ${[...new Set(result.tools_used)].join(", ")}` : ""
    return `AI ${name}${tools}`
  }
  return "truy vấn có tham số"
}

export async function askChat(question: string): Promise<ChatResponse> {
  const headers: Record<string, string> = { "Content-Type": "application/json" }
  try {
    const token = localStorage.getItem("eduvision.token")
    if (token) headers["Authorization"] = `Bearer ${token}`
  } catch {
    // Không truy cập được localStorage: gửi không kèm token, API sẽ trả 401
  }
  const response = await fetch(`${API_BASE_URL}/chat`, {
    method: "POST",
    headers,
    body: JSON.stringify({ question }),
  })
  if (!response.ok) {
    let detail = ""
    try {
      detail = (await response.json())?.detail ?? ""
    } catch {
      // thân phản hồi không phải JSON
    }
    if (response.status === 401) throw new Error("Phiên đăng nhập đã hết hạn, vui lòng đăng nhập lại.")
    if (response.status === 503) throw new Error("Chưa kết nối được kho dữ liệu, thử lại sau ít phút.")
    throw new Error(typeof detail === "string" && detail ? detail : `Lỗi ${response.status} khi gọi trợ lý.`)
  }
  return (await response.json()) as ChatResponse
}
