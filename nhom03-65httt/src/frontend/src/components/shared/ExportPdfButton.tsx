import { FileDown } from "lucide-react"

/**
 * Nút xuất PDF (X7): mở hộp thoại in của trình duyệt, chọn "Lưu dưới dạng PDF". Khung điều hướng được ẩn khi in
 * (quy tắc @media print trong index.css), không cần thư viện hay máy chủ dựng PDF.
 */
export default function ExportPdfButton({ title = "EduVision BI" }: { title?: string }) {
  const print = () => {
    const previous = document.title
    // Trình duyệt dùng tiêu đề trang làm tên tệp PDF mặc định.
    document.title = `${title} ${new Date().toISOString().slice(0, 10)}`
    try {
      window.print()
    } finally {
      document.title = previous
    }
  }

  return (
    <button
      type="button"
      onClick={print}
      data-print-hide
      className="flex h-8 items-center gap-1.5 rounded-lg border border-border px-3 text-xs font-medium text-muted-foreground hover:bg-muted"
    >
      <FileDown className="size-3.5" />
      Xuất PDF
    </button>
  )
}
