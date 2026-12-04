import { describe, expect, it } from "vitest"

import type { ReviewItem } from "@/services/api"
import { pickSamples } from "./trich-doan"

const item = (over: Partial<ReviewItem>): ReviewItem => ({
  review_key: 1, review_id: "r1", platform: "ELSA Speak", source: "Google Play", rating: 5, created_at: "2026-12-01",
  text: "Phát âm chuẩn và bài học rất dễ hiểu, mình học mỗi ngày", sentiment: "Tích cực", sentiment_score: 0.9,
  aspect: "Academic", aspects: ["Academic"], misaligned: false, ...over,
})

describe("Trích đoạn tiêu biểu", () => {
  it("bỏ câu không có số sao, lệch pha, quá ngắn hoặc không gắn khía cạnh", () => {
    const bad = [
      item({ review_key: 2, rating: null, source: "YouTube" }),
      item({ review_key: 3, misaligned: true }),
      item({ review_key: 4, text: "hay" }),
      item({ review_key: 5, aspects: [] }),
    ]
    expect(pickSamples([bad])).toEqual([])
  })

  it("mỗi cảm xúc một câu, ưu tiên nền tảng khác nhau", () => {
    const positive = [item({ review_key: 1 })]
    const negative = [item({ review_key: 2, rating: 1 }), item({ review_key: 3, rating: 1, platform: "VUIHOC" })]
    expect(pickSamples([positive, negative]).map((s) => s.review_key)).toEqual([1, 3])
  })
})
