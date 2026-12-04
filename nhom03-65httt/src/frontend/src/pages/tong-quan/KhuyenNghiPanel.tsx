import { useCallback, useEffect, useState } from "react"
import { AlertCircle, Inbox, LoaderCircle } from "lucide-react"

import { Panel, toneClass } from "@/components/shared/common"
import { fetchFeedbackSummary, fetchRecommendations, type Recommendation } from "@/services/khuyen-nghi"

const SOURCE_LABEL: Record<string, string> = { alert_n4: "Cảnh báo", forecast_m3: "Dự báo M3", aspect_m2: "Khía cạnh M2" }
const LEVEL: Record<string, { label: string; tone: string }> = {
  cao: { label: "Cao", tone: toneClass.negative },
  trung_binh: { label: "Trung bình", tone: toneClass.neutral },
  thap: { label: "Thấp", tone: toneClass.info },
}

/** Khuyến nghị tự sinh (D10) xếp theo điểm ưu tiên, kèm tỷ lệ người dùng đồng ý với nhãn AI (X2). */
export default function KhuyenNghiPanel() {
  const [items, setItems] = useState<Recommendation[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [agreement, setAgreement] = useState<{ total: number; agree_rate: number | null } | null>(null)

  const load = useCallback(() => {
    setError(null)
    setItems(null)
    fetchRecommendations(5)
      .then((res) => setItems(res.data))
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Không tải được khuyến nghị"))
    fetchFeedbackSummary()
      .then(setAgreement)
      .catch(() => setAgreement(null)) // ô phụ: lỗi thì ẩn, không chặn khuyến nghị
  }, [])

  useEffect(load, [load])

  return (
    <Panel title="Khuyến nghị hành động" subtitle="Sinh tự động từ cảnh báo, dự báo M3 và khía cạnh M2 · xếp theo điểm ưu tiên">
      {error && (
        <div role="alert" className="flex items-start gap-2 rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-xs text-destructive">
          <AlertCircle className="mt-0.5 size-4 shrink-0" />
          <span className="flex-1">{error}</span>
          <button type="button" onClick={load} className="font-semibold underline">Thử lại</button>
        </div>
      )}
      {!error && !items && (
        <div role="status" className="flex justify-center py-8 text-muted-foreground">
          <LoaderCircle className="size-5 animate-spin" />
        </div>
      )}
      {items && items.length === 0 && (
        <div className="flex flex-col items-center gap-1 py-8 text-center text-xs text-muted-foreground">
          <Inbox className="size-6" />
          Chưa có khuyến nghị. Khuyến nghị được sinh sau mỗi vòng cập nhật dữ liệu.
        </div>
      )}
      {items && items.length > 0 && (
        <ol className="flex flex-col gap-3">
          {items.map((item) => {
            const urgency = LEVEL[item.urgency ?? "thap"] ?? LEVEL.thap
            return (
              <li key={item.recommendation_key} className="rounded-xl border border-border p-3">
                <div className="flex items-start justify-between gap-2">
                  <p className="text-xs font-semibold leading-5 text-foreground">{item.insight}</p>
                  <span className={`shrink-0 rounded-full px-2 py-0.5 text-[9px] font-semibold ${urgency.tone}`}>Khẩn: {urgency.label}</span>
                </div>
                <p className="mt-1 text-[10px] leading-relaxed text-muted-foreground">{item.action}</p>
                <p className="mt-1.5 text-[10px] text-muted-foreground">
                  {SOURCE_LABEL[item.source] ?? item.source}
                  {item.department ? ` · ${item.department}` : ""}
                  {item.priority != null ? ` · điểm ưu tiên ${item.priority.toLocaleString("vi-VN", { maximumFractionDigits: 1 })}` : ""}
                </p>
              </li>
            )
          })}
        </ol>
      )}
      {agreement && (
        <p className="mt-3 border-t border-border pt-2 text-[10px] text-muted-foreground">
          {agreement.total === 0 || agreement.agree_rate == null
            ? "Chưa có phản hồi của người dùng về nhãn AI (bấm 👍 / 👎 ở Review Explorer)."
            : `Người dùng đồng ý với nhãn AI: ${(agreement.agree_rate * 100).toFixed(1).replace(".", ",")}% (${agreement.total} phản hồi).`}
        </p>
      )}
    </Panel>
  )
}
