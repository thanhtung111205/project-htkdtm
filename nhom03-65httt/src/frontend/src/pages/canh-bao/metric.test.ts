import { describe, expect, it } from "vitest"

import { formatMetric, metricLabel } from "./metric"

describe("Hiển thị cảnh báo theo loại", () => {
  it("đặt nhãn tiếng Việt cho mọi loại, kể cả theo phiên bản", () => {
    expect(metricLabel("share_of_voice_drop")).toBe("Tỷ trọng đánh giá trong nhóm giảm")
    expect(metricLabel("negative_rate_2w")).toBe("Tỷ lệ tiêu cực kỳ hai tuần")
    expect(metricLabel("negative_rate_version:3.1.2")).toContain("(phiên bản 3.1.2)")
  })

  it("mức giảm ghi theo điểm, tỷ lệ ghi theo phần trăm", () => {
    expect(formatMetric("share_of_voice_drop", 0.1049)).toBe("10,5 điểm %")
    expect(formatMetric("forecast_sentiment_drop", 18.25)).toBe("18,3 điểm")
    expect(formatMetric("aspect_negative_rate", 0.625)).toBe("62,5%")
    expect(formatMetric("negative_rate_2w", 0.5)).toBe("50,0%")
  })
})
