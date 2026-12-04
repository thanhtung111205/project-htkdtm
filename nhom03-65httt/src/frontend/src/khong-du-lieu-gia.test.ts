import { describe, expect, it } from "vitest"

/** D21: giao diện không được quay lại dùng dữ liệu giả. Quét mã nguồn (trừ tệp kiểm thử). */
const sources = import.meta.glob("./**/*.{ts,tsx}", { query: "?raw", import: "default", eager: true }) as Record<string, string>
const FORBIDDEN = [/mock-data/, /MockBadge|MockNotice/, /Dữ liệu minh họa|Mẫu minh họa/]

describe("Không còn dữ liệu giả (D21)", () => {
  const files = Object.entries(sources).filter(([path]) => !/\.test\.tsx?$/.test(path))

  it("quét được mã nguồn", () => {
    expect(files.length).toBeGreaterThan(30)
  })

  it.each(FORBIDDEN)("không tệp nào chứa %s", (pattern) => {
    expect(files.filter(([, text]) => pattern.test(text)).map(([path]) => path)).toEqual([])
  })
})
