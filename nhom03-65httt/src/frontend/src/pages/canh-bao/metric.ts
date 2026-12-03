/** Nhãn và cách hiển thị giá trị của các loại cảnh báo trong dw.fact_alert. */

const METRIC_LABEL: Record<string, string> = {
  negative_rate_2w: "Tỷ lệ tiêu cực kỳ hai tuần",
  aspect_negative_rate: "Tỷ lệ tiêu cực của khía cạnh trong tháng",
  forecast_sentiment_drop: "Sentiment Index dự báo giảm",
  share_of_voice_drop: "Tỷ trọng đánh giá trong nhóm giảm",
}

/** Cảnh báo theo phiên bản đặt tên <chỉ số>:<phiên bản>. */
export function metricLabel(name: string): string {
  const [base, version] = name.split(":", 2)
  const label = METRIC_LABEL[base] ?? base
  return version ? `${label} (phiên bản ${version})` : label
}

const vn = (value: number, digits: number) => value.toLocaleString("vi-VN", { maximumFractionDigits: digits })

export function formatMetric(name: string, value: number): string {
  const base = name.split(":", 1)[0]
  // Hai quy tắc "giảm": giá trị là mức giảm, không phải tỷ lệ.
  if (base === "share_of_voice_drop") return `${vn(value * 100, 1)} điểm %`
  if (base === "forecast_sentiment_drop") return `${vn(value, 1)} điểm`
  if (base.includes("rate")) return `${(value * 100).toFixed(1).replace(".", ",")}%`
  return vn(value, 2)
}
