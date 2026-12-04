import { describe, expect, it } from "vitest"

import {
  ALL_ASPECTS,
  ALL_PLATFORMS,
  DEFAULT_ASPECTS,
  EMPTY_FILTERS,
  activeFilterChips,
  filtersToApiParams,
  filtersToSearchParams,
  parseFilters,
} from "./review-filters"

describe("review-filters: URL <-> bộ lọc", () => {
  it("URL rỗng là không lọc gì", () => {
    expect(parseFilters(new URLSearchParams(""))).toEqual(EMPTY_FILTERS)
    expect(activeFilterChips(EMPTY_FILTERS)).toEqual([])
  })

  it("đọc đủ tham số mà dashboard D11 gửi sang", () => {
    const f = parseFilters(
      new URLSearchParams("platform=ELSA+Speak&version=4.2.1&aspect=Pricing&lang=vi&sentiment=tieu_cuc&page=3")
    )
    expect(f).toMatchObject({
      platform: "ELSA Speak",
      version: "4.2.1",
      aspect: "Pricing",
      lang: "vi",
      sentiment: "Tiêu cực", // mã trong kho được đổi sang nhãn hiển thị
      page: 3,
    })
  })

  it("bỏ qua giá trị sai thay vì làm hỏng trang", () => {
    const f = parseFilters(new URLSearchParams("rating=9&from=hom-qua&lang=klingon&source=tiktok&page=-4"))
    expect(f.rating).toBe(EMPTY_FILTERS.rating)
    expect(f.from).toBe("")
    expect(f.lang).toBe(EMPTY_FILTERS.lang)
    expect(f.source).toBe(EMPTY_FILTERS.source)
    expect(f.page).toBe(1)
  })

  it("ghi rồi đọc lại ra đúng bộ lọc (link chia sẻ giữ nguyên kết quả)", () => {
    const original = {
      ...EMPTY_FILTERS,
      platform: "DUOLINGO",
      version: "5.0",
      rating: "2",
      from: "2026-01-01",
      to: "2026-02-01",
      misaligned: true,
      page: 2,
    }
    const url = filtersToSearchParams(original).toString()
    expect(parseFilters(new URLSearchParams(url))).toEqual(original)
  })

  it("không ghi giá trị mặc định lên URL", () => {
    expect(filtersToSearchParams({ ...EMPTY_FILTERS, platform: "Busuu" }).toString()).toBe("platform=Busuu")
  })

  it("tham số API chỉ gồm bộ lọc đang bật", () => {
    const params = filtersToApiParams(
      { ...EMPTY_FILTERS, rating: "4", lang: "other", version: "1.0", from: "2026-03-01" },
      6
    )
    expect(params).toMatchObject({ rating: 4, lang: "other", version: "1.0", start_date: "2026-03-01", page: 1, page_size: 6 })
    expect(params.platform).toBeUndefined()
    expect(params.aspect).toBeUndefined()
  })

  it("chip gộp khoảng ngày thành một và đủ nhãn", () => {
    const chips = activeFilterChips({
      ...EMPTY_FILTERS,
      platform: "Busuu",
      from: "2026-01-01",
      to: "2026-01-31",
      lang: "vi",
    })
    expect(chips.map((c) => c.label)).toEqual(["Nền tảng: Busuu", "Ngôn ngữ: Tiếng Việt", "Ngày: 2026-01-01 → 2026-01-31"])
  })

  it("danh sách khía cạnh mặc định khớp 5 khía cạnh của kho, không lấy từ mock", () => {
    expect([...DEFAULT_ASPECTS]).toEqual(["Technical", "Academic", "Customer Service", "Pricing", "Other"])
    expect(ALL_ASPECTS).not.toBe(ALL_PLATFORMS)
  })
})
