import { useCallback, useEffect, useMemo, useRef, useState } from "react"
import { useSearchParams } from "react-router-dom"
import { AlertTriangle, ChevronLeft, ChevronRight, RefreshCw, Search, SearchX, X } from "lucide-react"

import { PageHeading, Panel, SelectControl, sentimentTone, toneClass } from "@/components/shared/common"
import FeedbackButtons from "@/components/shared/FeedbackButtons"
import { Skeleton } from "@/components/ui/skeleton"
import { fetchMyFeedback } from "@/services/khuyen-nghi"
import { fetchAspectList, fetchPlatforms, fetchReviews, type ReviewItem } from "@/services/api"
import {
  ALL_ASPECTS,
  ALL_PLATFORMS,
  DEFAULT_ASPECTS,
  EMPTY_FILTERS,
  LANG_OPTIONS,
  RATING_OPTIONS,
  SENTIMENT_OPTIONS,
  SOURCE_OPTIONS,
  activeFilterChips,
  filtersToApiParams,
  filtersToSearchParams,
  parseFilters,
  type ReviewFilters,
} from "@/services/review-filters"

const PAGE_SIZE = 6

const dateInputClass =
  "w-full rounded-lg border border-border bg-background px-3 py-2 text-xs text-foreground outline-none focus:border-indigo-400"

export default function ReviewExplorerPage() {
  // Nguồn sự thật của bộ lọc là URL: mở link từ dashboard là lọc sẵn, Back không mất bộ lọc, copy link gửi người khác.
  const [searchParams, setSearchParams] = useSearchParams()
  const filters = useMemo(() => parseFilters(searchParams), [searchParams])

  // Ô từ khóa gõ tự do, chỉ ghi vào URL khi bấm Enter hoặc rời ô để mỗi phím không sinh một bước lịch sử
  const [queryText, setQueryText] = useState(filters.q)
  useEffect(() => setQueryText(filters.q), [filters.q])

  const [platformNames, setPlatformNames] = useState<string[]>([])
  const [aspectOptions, setAspectOptions] = useState<string[]>([...DEFAULT_ASPECTS])

  const [reviews, setReviews] = useState<ReviewItem[]>([])
  const [total, setTotal] = useState(0)
  const [totalPages, setTotalPages] = useState(1)
  const [isLoading, setIsLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const updateFilters = useCallback(
    (patch: Partial<ReviewFilters>) => {
      // Đổi bộ lọc nào cũng về trang 1, trừ khi chính là đổi trang
      const next = { ...filters, page: 1, ...patch }
      setSearchParams(filtersToSearchParams(next))
    },
    [filters, setSearchParams]
  )

  const clearFilters = () => setSearchParams(new URLSearchParams())

  useEffect(() => {
    let mounted = true
    fetchPlatforms()
      .then((data) => mounted && setPlatformNames(data.map((p) => p.name)))
      .catch(() => {
        // Không có danh sách nền tảng thì ô chọn chỉ có giá trị đang chọn; trang vẫn dùng được
      })
    fetchAspectList()
      .then((list) => mounted && list.length > 0 && setAspectOptions(list))
      .catch(() => {
        // API lỗi: giữ danh sách mặc định khai báo trong services
      })
    return () => {
      mounted = false
    }
  }, [])

  // Chỉ nhận kết quả của lần gọi mới nhất để bộ lọc đổi nhanh không bị kết quả cũ ghi đè
  const requestId = useRef(0)
  const apiKey = filtersToSearchParams(filters).toString()

  const loadReviews = useCallback(async () => {
    const mine = ++requestId.current
    setIsLoading(true)
    setErrorMessage(null)
    try {
      const res = await fetchReviews(filtersToApiParams(parseFilters(new URLSearchParams(apiKey)), PAGE_SIZE))
      if (mine !== requestId.current) return
      setReviews(res.items)
      setTotal(res.total)
      setTotalPages(res.total_pages || 1)
    } catch (err) {
      if (mine !== requestId.current) return
      setErrorMessage(err instanceof Error ? err.message : "Không thể tải dữ liệu đánh giá từ API.")
    } finally {
      if (mine === requestId.current) setIsLoading(false)
    }
  }, [apiKey])

  useEffect(() => {
    void loadReviews()
  }, [loadReviews])

  // X2: phản hồi đã bấm của người đang đăng nhập cho các đánh giá trong trang
  const [feedback, setFeedback] = useState<Record<string, boolean>>({})
  useEffect(() => {
    if (reviews.length === 0) return
    let mounted = true
    fetchMyFeedback(reviews.map((r) => r.review_key))
      .then((list) => mounted && setFeedback(Object.fromEntries(list.map((f) => [`${f.review_key}:${f.label_type}:${f.label_value}`, f.agree]))))
      .catch(() => {
        // Không đọc được phản hồi cũ: nút vẫn bấm được
      })
    return () => {
      mounted = false
    }
  }, [reviews])

  const chips = activeFilterChips(filters)
  const withCurrent = (options: string[], current: string, all: string) =>
    options.includes(current) || current === all ? options : [...options, current]
  const platformOptions = withCurrent([ALL_PLATFORMS, ...platformNames], filters.platform, ALL_PLATFORMS)
  const aspectSelectOptions = withCurrent([ALL_ASPECTS, ...aspectOptions], filters.aspect, ALL_ASPECTS)

  return (
    <>
      <PageHeading
        eyebrow="KHO DỮ LIỆU ĐÁNH GIÁ"
        title="Review Explorer"
        description="Tìm kiếm, lọc và rà soát các đánh giá đã được AI gắn nhãn từ kho dữ liệu chuẩn."
      />

      <Panel
        title="Bộ lọc đánh giá"
        subtitle="Bộ lọc nằm trên địa chỉ trang: sao chép liên kết để gửi đúng kết quả cho người khác"
        action={
          <button
            type="button"
            onClick={clearFilters}
            disabled={chips.length === 0}
            className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-card px-3 py-1.5 text-xs font-medium text-foreground transition-colors hover:bg-muted disabled:cursor-not-allowed disabled:opacity-40"
          >
            <X className="h-3.5 w-3.5" /> Xóa bộ lọc
          </button>
        }
      >
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <label className="flex flex-col gap-1.5 text-[10px] font-medium text-muted-foreground">
            Tìm kiếm
            <div className="relative">
              <Search className="absolute left-3 top-2.5 text-muted-foreground" size={14} />
              <input
                value={queryText}
                onChange={(event) => setQueryText(event.target.value)}
                onBlur={() => queryText.trim() !== filters.q && updateFilters({ q: queryText.trim() })}
                onKeyDown={(event) => event.key === "Enter" && updateFilters({ q: queryText.trim() })}
                placeholder="Từ khóa trong nội dung..."
                className="w-full rounded-lg border border-border bg-background py-2 pl-9 pr-3 text-xs text-foreground outline-none focus:border-indigo-400"
              />
            </div>
          </label>
          <SelectControl
            label="Nền tảng"
            value={filters.platform}
            onChange={(platform) => updateFilters({ platform })}
            options={platformOptions}
          />
          <SelectControl
            label="Nguồn"
            value={filters.source}
            onChange={(source) => updateFilters({ source })}
            options={SOURCE_OPTIONS}
          />
          <SelectControl
            label="Cảm xúc (M1)"
            value={filters.sentiment}
            onChange={(sentiment) => updateFilters({ sentiment })}
            options={SENTIMENT_OPTIONS}
          />
          <SelectControl
            label="Khía cạnh (M2)"
            value={filters.aspect}
            onChange={(aspect) => updateFilters({ aspect })}
            options={aspectSelectOptions}
          />
          <SelectControl
            label="Số sao"
            value={filters.rating}
            onChange={(rating) => updateFilters({ rating })}
            options={RATING_OPTIONS}
          />
          <SelectControl
            label="Ngôn ngữ"
            value={filters.lang}
            onChange={(lang) => updateFilters({ lang })}
            options={LANG_OPTIONS}
          />
          <label className="flex flex-col gap-1.5 text-[10px] font-medium text-muted-foreground">
            Phiên bản ứng dụng
            <input
              key={filters.version}
              defaultValue={filters.version}
              onBlur={(event) => event.target.value.trim() !== filters.version && updateFilters({ version: event.target.value.trim() })}
              onKeyDown={(event) => event.key === "Enter" && updateFilters({ version: event.currentTarget.value.trim() })}
              placeholder="Ví dụ 4.2.1"
              className={dateInputClass}
            />
          </label>
          <label className="flex flex-col gap-1.5 text-[10px] font-medium text-muted-foreground">
            Từ ngày
            <input
              type="date"
              value={filters.from}
              max={filters.to || undefined}
              onChange={(event) => updateFilters({ from: event.target.value })}
              className={dateInputClass}
            />
          </label>
          <label className="flex flex-col gap-1.5 text-[10px] font-medium text-muted-foreground">
            Đến ngày
            <input
              type="date"
              value={filters.to}
              min={filters.from || undefined}
              onChange={(event) => updateFilters({ to: event.target.value })}
              className={dateInputClass}
            />
          </label>
        </div>

        <label className="mt-4 flex w-fit cursor-pointer items-center gap-2 text-xs text-muted-foreground">
          <input
            type="checkbox"
            checked={filters.misaligned}
            onChange={(event) => updateFilters({ misaligned: event.target.checked })}
          />
          Chỉ hiện đánh giá lệch pha (số sao và nội dung mâu thuẫn)
        </label>

        {chips.length > 0 && (
          <ul className="mt-4 flex flex-wrap gap-2" aria-label="Bộ lọc đang bật">
            {chips.map((chip) => (
              <li key={chip.fields.join("-")}>
                <button
                  type="button"
                  onClick={() => updateFilters(Object.fromEntries(chip.fields.map((f) => [f, EMPTY_FILTERS[f]])))}
                  aria-label={`Bỏ bộ lọc ${chip.label}`}
                  className="inline-flex items-center gap-1.5 rounded-full border border-indigo-400/40 bg-indigo-500/10 px-2.5 py-1 text-[11px] font-medium text-indigo-700 transition-colors hover:bg-indigo-500/20 dark:text-indigo-300"
                >
                  {chip.label}
                  <X className="h-3 w-3" />
                </button>
              </li>
            ))}
          </ul>
        )}
      </Panel>

      <Panel
        title="Kết quả đánh giá"
        subtitle={
          errorMessage
            ? "Không tải được kết quả"
            : isLoading
              ? "Đang tải dữ liệu từ máy chủ API..."
              : `${total} đánh giá phù hợp với bộ lọc (trang ${filters.page}/${totalPages})`
        }
        className="mt-4"
      >
        {errorMessage ? (
          <div role="alert" className="rounded-xl border border-destructive/30 bg-destructive/5 p-6 text-center">
            <div className="mx-auto mb-2.5 flex h-10 w-10 items-center justify-center rounded-full bg-destructive/10 text-destructive">
              <AlertTriangle className="h-5 w-5" />
            </div>
            <h3 className="text-sm font-semibold text-foreground">Không thể tải danh sách đánh giá</h3>
            <p className="mx-auto mt-1 max-w-md text-xs text-muted-foreground">{errorMessage}</p>
            <button
              type="button"
              onClick={() => void loadReviews()}
              className="mt-4 inline-flex items-center gap-1.5 rounded-lg border border-border bg-card px-3.5 py-1.5 text-xs font-medium text-foreground transition-colors hover:bg-muted"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Thử lại
            </button>
          </div>
        ) : isLoading ? (
          <div className="space-y-4" role="status" aria-label="Đang tải đánh giá">
            {Array.from({ length: PAGE_SIZE }, (_, i) => (
              <div key={i} className="flex gap-4 border-t border-border pt-4 first:border-t-0 first:pt-0">
                <Skeleton className="h-14 flex-1" />
                <Skeleton className="h-14 w-28" />
                <Skeleton className="h-14 w-20" />
              </div>
            ))}
          </div>
        ) : reviews.length === 0 ? (
          <div className="py-12 text-center">
            <div className="mx-auto mb-2.5 flex h-10 w-10 items-center justify-center rounded-full bg-muted text-muted-foreground">
              <SearchX className="h-5 w-5" />
            </div>
            <h3 className="text-sm font-semibold text-foreground">Không có đánh giá khớp bộ lọc</h3>
            <p className="mx-auto mt-1 max-w-md text-xs text-muted-foreground">
              {chips.length > 0
                ? "Thử bỏ bớt một vài bộ lọc (bấm vào chip phía trên) hoặc mở rộng khoảng ngày."
                : "Kho dữ liệu chưa có đánh giá nào."}
            </p>
            {chips.length > 0 && (
              <button
                type="button"
                onClick={clearFilters}
                className="mt-4 inline-flex items-center gap-1.5 rounded-lg border border-border bg-card px-3.5 py-1.5 text-xs font-medium text-foreground transition-colors hover:bg-muted"
              >
                <X className="h-3.5 w-3.5" /> Xóa bộ lọc
              </button>
            )}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[900px] text-left text-xs">
              <thead>
                <tr className="text-[10px] uppercase tracking-wider text-muted-foreground">
                  <th className="pb-3 font-medium">Đánh giá</th>
                  <th className="pb-3 font-medium">Nền tảng / Nguồn</th>
                  <th className="pb-3 font-medium">Số sao</th>
                  <th className="pb-3 font-medium">Cảm xúc (M1)</th>
                  <th className="pb-3 font-medium">Khía cạnh (M2)</th>
                  <th className="pb-3 font-medium">Phiên bản</th>
                  <th className="pb-3 font-medium">Ngày đăng</th>
                  <th className="pb-3 font-medium">Cờ lệch pha</th>
                </tr>
              </thead>
              <tbody>
                {reviews.map((row) => (
                  <tr key={row.review_key || row.review_id} className="border-t border-border align-top">
                    <td className="max-w-[360px] py-4 pr-4">
                      <div className="mb-1 text-[10px] font-semibold text-indigo-600 dark:text-indigo-300">{row.review_id}</div>
                      <p className="leading-relaxed text-foreground/80">{row.text || "—"}</p>
                    </td>
                    <td className="py-4">
                      <div className="font-semibold text-foreground">{row.platform}</div>
                      <div className="mt-1 text-[10px] text-muted-foreground">{row.source}</div>
                    </td>
                    <td className="py-4">
                      <span className="font-semibold text-foreground">{row.rating ? `${row.rating} ★` : "—"}</span>
                    </td>
                    <td className="py-4">
                      {row.sentiment ? (
                        <span className="inline-flex items-center gap-1 whitespace-nowrap">
                          <span className={`whitespace-nowrap rounded-full px-2 py-1 text-[10px] font-medium ${sentimentTone(row.sentiment)}`}>
                          {row.sentiment}
                          </span>
                          <FeedbackButtons reviewKey={row.review_key} labelType="sentiment" labelValue={row.sentiment} initial={feedback[`${row.review_key}:sentiment:${row.sentiment}`] ?? null} />
                        </span>
                      ) : (
                        <span className="text-muted-foreground" title="Chưa có nhãn M1 cho đánh giá này">
                          Chưa gắn nhãn
                        </span>
                      )}
                    </td>
                    <td className="py-4">
                      {row.aspects && row.aspects.length > 0 ? (
                        <div className="flex flex-wrap gap-1">
                          {row.aspects.map((a) => (
                            <span key={a} className="inline-flex items-center gap-1 whitespace-nowrap rounded-md border border-border px-2 py-1 text-[10px] text-foreground/80">
                              {a}
                              <FeedbackButtons reviewKey={row.review_key} labelType="aspect" labelValue={a} initial={feedback[`${row.review_key}:aspect:${a}`] ?? null} />
                            </span>
                          ))}
                        </div>
                      ) : (
                        <span className="text-muted-foreground" title="Chưa có nhãn M2 cho đánh giá này">
                          Chưa gắn nhãn
                        </span>
                      )}
                    </td>
                    <td className="whitespace-nowrap py-4 text-foreground/80">
                      {row.app_version && row.app_version !== "khong_ro" ? row.app_version : <span className="text-muted-foreground">Không rõ</span>}
                    </td>
                    <td className="whitespace-nowrap py-4 text-muted-foreground">{row.created_at || "—"}</td>
                    <td className="py-4">
                      {row.misaligned ? (
                        <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-1 text-[10px] font-medium ${toneClass.neutral}`}>
                          <AlertTriangle size={11} />
                          Lệch pha
                        </span>
                      ) : (
                        <span className="text-muted-foreground">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {!errorMessage && !isLoading && total > 0 && (
          <div className="mt-4 flex items-center justify-between border-t border-border pt-4 text-xs text-muted-foreground">
            <span>
              Trang {filters.page}/{totalPages} (Tổng cộng {total} đánh giá)
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => updateFilters({ page: Math.max(1, filters.page - 1) })}
                disabled={filters.page <= 1}
                aria-label="Trang trước"
                className="grid size-8 place-items-center rounded-lg border border-border hover:bg-muted disabled:opacity-40"
              >
                <ChevronLeft size={15} />
              </button>
              <button
                type="button"
                onClick={() => updateFilters({ page: Math.min(totalPages, filters.page + 1) })}
                disabled={filters.page >= totalPages}
                aria-label="Trang sau"
                className="grid size-8 place-items-center rounded-lg border border-border hover:bg-muted disabled:opacity-40"
              >
                <ChevronRight size={15} />
              </button>
            </div>
          </div>
        )}
      </Panel>
    </>
  )
}
