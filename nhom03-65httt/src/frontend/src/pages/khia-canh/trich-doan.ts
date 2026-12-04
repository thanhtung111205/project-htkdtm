import { fetchReviews, type ReviewItem } from "@/services/api"

const MIN_LENGTH = 25
const MAX_LENGTH = 220
const MOODS = ["Tích cực", "Tiêu cực", "Trung lập"] as const

/**
 * Chọn trích đoạn tiêu biểu cho mục "Tiếng nói học viên": đủ dài để đọc được, đã gắn khía cạnh, và nhãn M1 không
 * trái ngược số sao (bỏ đánh giá lệch pha và nguồn không có sao như YouTube), mỗi cảm xúc một câu, ưu tiên khác nền tảng.
 */
export function pickSamples(groups: ReviewItem[][]): ReviewItem[] {
  const picked: ReviewItem[] = []
  for (const items of groups) {
    const usable = items.filter((item) => {
      const length = item.text?.trim().length ?? 0
      return (
        length >= MIN_LENGTH && length <= MAX_LENGTH && item.rating != null && !item.misaligned && item.aspects.length > 0 &&
        !picked.some((p) => p.review_key === item.review_key)
      )
    })
    const fresh = usable.find((item) => !picked.some((p) => p.platform === item.platform))
    const choice = fresh ?? usable[0]
    if (choice) picked.push(choice)
  }
  return picked
}

export async function loadSamples(): Promise<ReviewItem[]> {
  const groups = await Promise.all(
    MOODS.map((sentiment) => fetchReviews({ sentiment, lang: "vi", page: 1, page_size: 60 }).then((res) => res.items ?? []))
  )
  return pickSamples(groups)
}
