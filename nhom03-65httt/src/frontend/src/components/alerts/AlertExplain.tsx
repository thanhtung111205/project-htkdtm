import { Fragment, useState, type ReactNode } from "react"
import { LoaderCircle, Sparkles } from "lucide-react"

import { fetchApi } from "@/services/api"

/** GET /api/v1/alerts/{id}/explain: nguyên nhân có thể của cảnh báo (so kỳ, khía cạnh tăng tiêu cực, đánh giá mẫu). */
export interface AlertExplanation {
  alert_key: number
  explanation: string
  mode: "llm" | "quy_tac" | string
  model?: string | null
  fallback_reason?: string | null
}

export function fetchAlertExplanation(alertKey: number): Promise<AlertExplanation> {
  return fetchApi<AlertExplanation>(`/alerts/${alertKey}/explain`)
}

/** Giữ xuống dòng và **chữ đậm**; không dùng innerHTML. */
function BoldText({ text }: { text: string }) {
  return (
    <>
      {text.split("\n").map((line, lineIndex) => {
        const parts: ReactNode[] = line.split(/(\*\*[^*]+\*\*)/g).map((part, index) =>
          part.startsWith("**") && part.endsWith("**") ? <strong key={index}>{part.slice(2, -2)}</strong> : part,
        )
        return (
          <Fragment key={lineIndex}>
            {lineIndex > 0 && <br />}
            {parts}
          </Fragment>
        )
      })}
    </>
  )
}

/** Nút "Vì sao?" dưới mỗi cảnh báo: bấm mới gọi API (tránh gọi LLM cho mọi cảnh báo khi mở trang). */
export function AlertExplain({ alertKey }: { alertKey: number }) {
  const [state, setState] = useState<"idle" | "loading" | "done" | "error">("idle")
  const [result, setResult] = useState<AlertExplanation | null>(null)
  const [error, setError] = useState("")

  const load = async () => {
    setState("loading")
    try {
      setResult(await fetchAlertExplanation(alertKey))
      setState("done")
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không lấy được giải thích.")
      setState("error")
    }
  }

  if (state === "idle" || state === "loading") {
    return (
      <button
        onClick={load}
        disabled={state === "loading"}
        className="mt-3 flex items-center gap-1.5 rounded-lg border border-indigo-200 px-3 py-1.5 text-[11px] font-semibold text-indigo-600 hover:bg-indigo-500/10 disabled:opacity-60"
      >
        {state === "loading" ? <LoaderCircle size={13} className="animate-spin" /> : <Sparkles size={13} />}
        {state === "loading" ? "Đang phân tích nguyên nhân..." : "Vì sao? Phân tích nguyên nhân"}
      </button>
    )
  }
  if (state === "error") {
    return (
      <p className="mt-3 text-[11px] text-rose-600">
        {error}{" "}
        <button onClick={load} className="font-semibold underline">Thử lại</button>
      </p>
    )
  }
  return (
    <div className="mt-3 rounded-xl border border-indigo-200 bg-indigo-500/5 p-3" data-testid="alert-explanation">
      <div className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-indigo-600">
        <Sparkles size={12} />Nguyên nhân có thể
      </div>
      <p className="mt-1 text-xs leading-relaxed text-foreground/85">
        <BoldText text={result?.explanation ?? ""} />
      </p>
      <p className="mt-2 text-[10px] text-muted-foreground">
        So 30 ngày đến ngày phát hiện với 90 ngày trước đó ·{" "}
        {result?.mode === "llm" ? "AI viết từ số liệu đã kiểm tra" : "tổng hợp theo quy tắc từ kho dữ liệu"}
      </p>
    </div>
  )
}
