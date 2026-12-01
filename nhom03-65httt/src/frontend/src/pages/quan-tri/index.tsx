import { useState } from "react"

import { PageHeading } from "@/components/shared/common"
import RefreshPanel from "./RefreshPanel"
import NguoiDungTab from "./tabs/NguoiDungTab"
import NguonDuLieuTab from "./tabs/NguonDuLieuTab"
import NhatKyTab from "./tabs/NhatKyTab"
import SuKienTab from "./tabs/SuKienTab"

/**
 * Trang Quản trị (chỉ Admin). Mỗi tab là một tệp riêng trong ./tabs để nhiều người làm song song không xung đột:
 * Nguồn dữ liệu (A3), Nhật ký (A2), Sự kiện và Người dùng (G13) đọc API thật; nút cập nhật (A1).
 */
const TABS = [
  { key: "nguon", label: "Nguồn dữ liệu & ETL", Component: NguonDuLieuTab },
  { key: "nhat-ky", label: "Nhật ký", Component: NhatKyTab },
  { key: "su-kien", label: "Sự kiện", Component: SuKienTab },
  { key: "nguoi-dung", label: "Người dùng", Component: NguoiDungTab },
] as const

type TabKey = (typeof TABS)[number]["key"]

export default function QuanTriPage() {
  const [tab, setTab] = useState<TabKey>("nguon")
  const Active = TABS.find((item) => item.key === tab)?.Component ?? NguonDuLieuTab

  return (
    <>
      <PageHeading
        eyebrow="QUẢN LÝ HỆ THỐNG"
        title="Quản trị"
        description="Cập nhật dữ liệu, bật/tắt nguồn, nhật ký ETL, bảng sự kiện và người dùng. Chỉ vai trò Admin truy cập được."
      />

      <RefreshPanel />

      <div className="mb-4 flex items-center border-b border-border">
        <div className="flex gap-1">
          {TABS.map((item) => (
            <button
              key={item.key}
              onClick={() => setTab(item.key)}
              className={`border-b-2 px-4 py-3 text-xs font-medium ${
                tab === item.key ? "border-indigo-600 text-indigo-600" : "border-transparent text-muted-foreground"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      <Active />
    </>
  )
}
