import { useEffect, useState } from "react"
import { ThumbsDown, ThumbsUp } from "lucide-react"
import { toast } from "sonner"

import { sendFeedback, type LabelType } from "@/services/khuyen-nghi"

/**
 * Nút đồng ý / không đồng ý với một nhãn AI (X2). Đổi trạng thái ngay khi bấm; ghi lỗi thì trả về trạng thái cũ.
 */
export default function FeedbackButtons({
  reviewKey,
  labelType,
  labelValue,
  initial = null,
}: {
  reviewKey: number
  labelType: LabelType
  labelValue: string
  initial?: boolean | null
}) {
  const [agree, setAgree] = useState<boolean | null>(initial)
  const [busy, setBusy] = useState(false)
  useEffect(() => setAgree(initial), [initial])

  const press = async (value: boolean) => {
    if (busy || agree === value) return
    const previous = agree
    setAgree(value)
    setBusy(true)
    try {
      await sendFeedback({ review_key: reviewKey, label_type: labelType, label_value: labelValue, agree: value })
    } catch (err) {
      setAgree(previous)
      toast.error(err instanceof Error ? err.message : "Không ghi được phản hồi")
    } finally {
      setBusy(false)
    }
  }

  return (
    <span className="inline-flex items-center gap-0.5 align-middle">
      {([true, false] as const).map((value) => (
        <button
          key={String(value)}
          type="button"
          aria-pressed={agree === value}
          aria-label={`${value ? "Đồng ý" : "Không đồng ý"} với nhãn ${labelValue}`}
          disabled={busy}
          onClick={() => void press(value)}
          className={`grid size-5 place-items-center rounded hover:bg-muted ${
            agree === value ? (value ? "text-emerald-600" : "text-rose-600") : "text-muted-foreground/60"
          }`}
        >
          {value ? <ThumbsUp size={11} /> : <ThumbsDown size={11} />}
        </button>
      ))}
    </span>
  )
}
