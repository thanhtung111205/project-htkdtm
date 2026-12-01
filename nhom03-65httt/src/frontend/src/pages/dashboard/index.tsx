import React, { useState, useRef } from "react"
import {
  Maximize2,
  Minimize2,
  RefreshCw,
  ExternalLink,
  AlertTriangle,
  Info,
  LineChart,
} from "lucide-react"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { Badge } from "@/components/ui/badge"
import { embedDashboard } from "@superset-ui/embedded-sdk"
import { fetchGuestToken } from "@/services/mo-rong"
import { makeGuestTokenRefresher } from "@/lib/guest-token"

/**
 * 6 dashboard theo đề cương. Nhúng theo SLUG (gán cố định trong bản xuất src/bi/superset/dashboards/**), không theo ID,
 * vì ID do Superset tự cấp theo thứ tự nhập nên mỗi máy một khác.
 */
const DASHBOARDS = [
  { slug: "tong-quan-bhi", label: "Tổng quan và BHI" },
  { slug: "so-sanh-nen-tang", label: "So sánh nền tảng" },
  { slug: "phan-tich-khia-canh", label: "Khía cạnh (ABSA)" },
  { slug: "su-kien-bien-dong", label: "Sự kiện và biến động" },
  { slug: "du-bao-khuyen-nghi", label: "Dự báo và khuyến nghị" },
  { slug: "suc-khoe-pipeline", label: "Sức khỏe pipeline" },
] as const

type DashboardSlug = (typeof DASHBOARDS)[number]["slug"]

/** Lấy origin Superset từ VITE_SUPERSET_DASHBOARD_URL (giữ nguyên biến cũ, ví dụ http://localhost:8088/superset/dashboard/4/...). */
function supersetOrigin(configured: string | undefined): string | null {
  if (!configured) return null
  try {
    return new URL(configured).origin
  } catch {
    return null
  }
}

function initialSlug(): DashboardSlug {
  const wanted = new URLSearchParams(window.location.search).get("d")
  return DASHBOARDS.find((d) => d.slug === wanted)?.slug ?? DASHBOARDS[0].slug
}

export default function DashboardPage() {
  const origin = supersetOrigin(import.meta.env.VITE_SUPERSET_DASHBOARD_URL)
  const [slug, setSlug] = useState<DashboardSlug>(initialSlug)
  const supersetUrl = origin ? `${origin}/superset/dashboard/${slug}/?standalone=true` : ""
  const [isLoading, setIsLoading] = useState(true)
  const [hasError, setHasError] = useState(false)
  const [isFullscreen, setIsFullscreen] = useState(false)
  const containerRef = useRef<HTMLDivElement>(null)
  const iframeRef = useRef<HTMLIFrameElement>(null)
  const mountRef = useRef<HTMLDivElement>(null)
  // guest: nhúng bằng guest token (không cần đăng nhập Superset); login: iframe cũ, cần đăng nhập Superset
  const [mode, setMode] = useState<"guest" | "login">("guest")
  const [reloadKey, setReloadKey] = useState(0)
  // Gia hạn guest token thất bại (API tắt, mất mạng): dashboard vẫn hiện số cũ, báo người dùng và để SDK tự thử lại.
  const [tokenStale, setTokenStale] = useState(false)

  React.useEffect(() => {
    if (!origin || !mountRef.current) return
    let cancelled = false
    const mount = mountRef.current
    setIsLoading(true)
    setHasError(false)
    setTokenStale(false)
    fetchGuestToken(slug)
      .then(async (first) => {
        if (cancelled) return
        await embedDashboard({
          id: first.embedded_id,
          supersetDomain: first.superset_domain,
          mountPoint: mount,
          // SDK gọi lại hàm này khi token sắp hết hạn (5 phút), ngoài try/catch của trang: hàm không được ném lỗi.
          fetchGuestToken: makeGuestTokenRefresher(() => fetchGuestToken(slug), first.token, {
            onFail: () => {
              if (!cancelled) setTokenStale(true)
            },
            onOk: () => {
              if (!cancelled) setTokenStale(false)
            },
          }),
          dashboardUiConfig: { hideTitle: true, filters: { expanded: false } },
        })
        if (cancelled) return
        const frame = mount.querySelector("iframe")
        if (frame) {
          frame.style.width = "100%"
          frame.style.height = "100%"
          frame.style.border = "0"
        }
        // embedDashboard chỉ trả về SAU khi iframe đã tải xong và bắt tay với Superset, nên sự kiện "load" đã qua:
        // tắt khung chờ ngay tại đây (gắn bộ nghe "load" lúc này sẽ không bao giờ chạy).
        setIsLoading(false)
        setMode("guest")
      })
      .catch(() => {
        if (cancelled) return
        mount.innerHTML = ""
        setMode("login") // API chưa cấu hình Superset hoặc Superset chưa bật nhúng: quay về iframe cần đăng nhập
      })
    return () => {
      cancelled = true
      mount.innerHTML = ""
    }
  }, [origin, slug, reloadKey])

  const toggleFullscreen = async () => {
    if (!containerRef.current) return

    if (!document.fullscreenElement) {
      try {
        await containerRef.current.requestFullscreen()
        setIsFullscreen(true)
      } catch (err) {
        console.error("Lỗi khi mở toàn màn hình:", err)
      }
    } else {
      try {
        await document.exitFullscreen()
        setIsFullscreen(false)
      } catch (err) {
        console.error("Lỗi khi thoát toàn màn hình:", err)
      }
    }
  }

  React.useEffect(() => {
    const handleFullscreenChange = () => {
      setIsFullscreen(!!document.fullscreenElement)
    }
    document.addEventListener("fullscreenchange", handleFullscreenChange)
    return () => document.removeEventListener("fullscreenchange", handleFullscreenChange)
  }, [])

  const selectDashboard = (next: DashboardSlug) => {
    if (next === slug) return
    setSlug(next)
    setIsLoading(true)
    setHasError(false)
    // Ghi vào ?d= để tải lại trang hoặc gửi link vẫn mở đúng dashboard.
    const url = new URL(window.location.href)
    url.searchParams.set("d", next)
    window.history.replaceState(null, "", url)
  }

  const reloadIframe = () => {
    if (mode === "guest") {
      setReloadKey((k) => k + 1)
      return
    }
    if (iframeRef.current) {
      setIsLoading(true)
      setHasError(false)
      iframeRef.current.src = iframeRef.current.src
    }
  }

  return (
    <div className="space-y-4">
      {/* Số liệu là thật (Superset truy vấn thẳng dw.*). Nhúng bằng guest token; lỗi thì quay về iframe cần đăng nhập. */}
      {mode === "login" && (
        <div className="flex items-start gap-2 rounded-lg border border-sky-200 bg-sky-50 px-3 py-2 text-xs text-sky-800">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <span>
            Chưa lấy được guest token (API chưa cấu hình SUPERSET_ADMIN_PASSWORD hoặc Superset chưa bật nhúng), nên cần đăng
            nhập Superset trên trình duyệt này (
            <a href={origin ?? "#"} target="_blank" rel="noopener noreferrer" className="font-semibold underline">mở Superset</a>).
          </span>
        </div>
      )}
      {mode === "guest" && tokenStale && (
        <div
          role="alert"
          className="flex flex-wrap items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-300"
        >
          <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
          <span className="flex-1">
            Phiên xem dashboard đã hết hạn và chưa gia hạn được (API hoặc mạng đang lỗi). Hệ thống đang tự thử lại; số liệu
            có thể chưa cập nhật.
          </span>
          <Button variant="outline" size="sm" onClick={reloadIframe} className="h-7 gap-1.5 text-xs cursor-pointer">
            <RefreshCw className="h-3.5 w-3.5" />
            Tải lại
          </Button>
        </div>
      )}
      {/* Page Header responsive */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-0.5">
          <div className="flex items-center gap-2 flex-wrap">
            <h1 className="text-xl sm:text-2xl font-bold tracking-tight">Dashboard Superset</h1>
            <Badge variant="outline" className="text-[11px] py-0 h-5">
              Apache Superset Embedded
            </Badge>
          </div>
          <p className="text-xs sm:text-sm text-muted-foreground">
            Trực quan hóa chỉ số BHI, phân tích cảm xúc và so sánh đa chiều giữa 9 nền tảng E-learning.
          </p>
        </div>

        {supersetUrl && (
          <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={reloadIframe}
              className="gap-1.5 text-xs h-8 cursor-pointer"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? "animate-spin" : ""}`} />
              <span>Làm mới</span>
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={toggleFullscreen}
              className="gap-1.5 text-xs h-8 cursor-pointer"
            >
              {isFullscreen ? (
                <>
                  <Minimize2 className="h-3.5 w-3.5" />
                  <span>Thu nhỏ</span>
                </>
              ) : (
                <>
                  <Maximize2 className="h-3.5 w-3.5" />
                  <span>Toàn màn hình</span>
                </>
              )}
            </Button>
            <Button
              variant="secondary"
              size="sm"
              asChild
              className="gap-1.5 text-xs h-8"
            >
              <a href={supersetUrl} target="_blank" rel="noopener noreferrer">
                <ExternalLink className="h-3.5 w-3.5" />
                <span>Mở tab mới</span>
              </a>
            </Button>
          </div>
        )}
      </div>

      {supersetUrl && (
        <div className="flex gap-1 overflow-x-auto border-b border-border" role="tablist">
          {DASHBOARDS.map((d, i) => (
            <button
              key={d.slug}
              role="tab"
              aria-selected={slug === d.slug}
              onClick={() => selectDashboard(d.slug)}
              className={`shrink-0 border-b-2 px-3 py-2.5 text-xs font-medium transition-colors ${
                slug === d.slug
                  ? "border-indigo-600 text-indigo-600"
                  : "border-transparent text-muted-foreground hover:text-foreground"
              }`}
            >
              <span className="mr-1 text-muted-foreground">{i + 1}.</span>
              {d.label}
            </button>
          ))}
        </div>
      )}

      {/* Main Content Area */}
      {!supersetUrl ? (
        /* Thẻ giữ chỗ khi chưa cấu hình Superset */
        <Card className="border-border/80 shadow-sm">
          <CardHeader className="text-center pb-2 px-4 sm:px-6">
            <div className="mx-auto mb-2.5 flex h-12 w-12 sm:h-14 sm:w-14 items-center justify-center rounded-2xl bg-amber-500/10 text-amber-600 dark:text-amber-400">
              <LineChart className="h-6 w-6 sm:h-7 sm:w-7" />
            </div>
            <CardTitle className="text-lg sm:text-xl font-bold">Chưa cấu hình Superset</CardTitle>
            <CardDescription className="text-xs sm:text-sm max-w-md mx-auto">
              Biến môi trường <code>VITE_SUPERSET_DASHBOARD_URL</code> hiện đang để trống hoặc chưa được cấu hình.
            </CardDescription>
          </CardHeader>

          <CardContent className="max-w-xl mx-auto space-y-3.5 px-4 sm:px-6 pt-1">
            <div className="rounded-lg border border-border bg-muted/40 p-3 sm:p-4 text-xs space-y-2">
              <div className="flex items-center gap-1.5 font-semibold text-foreground">
                <Info className="h-4 w-4 text-primary shrink-0" />
                <span>Hướng dẫn cấu hình kết nối Superset:</span>
              </div>
              <ol className="list-decimal list-inside space-y-1.5 text-muted-foreground pl-0.5 leading-relaxed">
                <li>
                  Tạo tệp <code>.env</code> tại thư mục <code>nhom03-65httt/src/frontend/</code> (theo mẫu <code>.env.example</code>).
                </li>
                <li>
                  Gán URL dashboard nhúng của Superset:
                  <div className="my-1 rounded bg-background p-2 font-mono text-[11px] text-foreground border border-border overflow-x-auto">
                    VITE_SUPERSET_DASHBOARD_URL=http://localhost:8088/superset/dashboard/.../?standalone=true
                  </div>
                </li>
                <li>
                  Khởi động lại máy chủ dev (<code>npm run dev</code>).
                </li>
              </ol>
            </div>

            <div className="flex items-center justify-center gap-2 text-[11px] sm:text-xs text-muted-foreground text-center">
              <span>Đề cương mục 5 & 11: 6 Dashboard so sánh 9 nền tảng E-learning</span>
            </div>
          </CardContent>
        </Card>
      ) : (
        /* Khung Iframe Responsive */
        <div
          ref={containerRef}
          className={`relative w-full overflow-hidden rounded-xl border border-border bg-card shadow-sm transition-all ${
            isFullscreen
              ? "fixed inset-0 z-50 rounded-none border-0 h-screen w-screen"
              : "min-h-[420px] sm:min-h-[550px] md:min-h-[620px] aspect-video"
          }`}
        >
          {/* Skeleton Loading State */}
          {isLoading && !hasError && (
            <div className="absolute inset-0 flex flex-col gap-3 p-4 sm:p-6 bg-card z-10">
              <div className="flex items-center justify-between">
                <Skeleton className="h-7 w-48 sm:w-64" />
                <Skeleton className="h-7 w-24 sm:w-32" />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <Skeleton className="h-20 sm:h-24 w-full" />
                <Skeleton className="h-20 sm:h-24 w-full" />
                <Skeleton className="h-20 sm:h-24 w-full" />
              </div>
              <Skeleton className="flex-1 w-full min-h-[300px]" />
            </div>
          )}

          {/* Error Message */}
          {hasError && (
            <div className="absolute inset-0 flex flex-col items-center justify-center p-4 sm:p-6 bg-card z-10 text-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-destructive/10 text-destructive mb-2.5">
                <AlertTriangle className="h-6 w-6" />
              </div>
              <h3 className="font-semibold text-base sm:text-lg text-foreground">Không thể tải Dashboard Superset</h3>
              <p className="text-xs sm:text-sm text-muted-foreground max-w-md mt-1 leading-relaxed">
                Không thể kết nối đến máy chủ Superset tại URL đã cấu hình. Vui lòng kiểm tra Docker Superset đã chạy và hỗ trợ nhúng iframe.
              </p>
              <div className="flex flex-wrap gap-2 mt-3.5 justify-center">
                <Button variant="outline" size="sm" onClick={reloadIframe} className="cursor-pointer text-xs">
                  <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
                  Thử lại
                </Button>
                <Button variant="secondary" size="sm" asChild className="text-xs">
                  <a href={supersetUrl} target="_blank" rel="noopener noreferrer">
                    <ExternalLink className="mr-1.5 h-3.5 w-3.5" />
                    Mở trực tiếp
                  </a>
                </Button>
              </div>
            </div>
          )}

          {/* Nhúng bằng guest token: SDK tạo iframe bên trong khung này */}
          <div ref={mountRef} data-testid="superset-mount" className={mode === "guest" ? "absolute inset-0" : "hidden"} />

          {/* Iframe dự phòng (cần đăng nhập Superset) */}
          {mode === "login" && <iframe
            key={slug}
            ref={iframeRef}
            src={supersetUrl}
            title="EduVision BI - Apache Superset Dashboard"
            className="w-full h-full min-h-[420px] sm:min-h-[550px] md:min-h-[620px] border-0"
            allow="fullscreen"
            onLoad={() => setIsLoading(false)}
            onError={() => {
              setIsLoading(false)
              setHasError(true)
            }}
          />}
        </div>
      )}
    </div>
  )
}
