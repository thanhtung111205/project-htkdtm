import { ShieldCheck, UserRound } from "lucide-react"

import { useAuth } from "@/auth/AuthContext"
import { Panel, toneClass } from "@/components/shared/common"

/**
 * Tab Người dùng: chỉ xem. Hệ thống có hai tài khoản cấu hình ở máy chủ (AUTH_ADMIN_* và AUTH_VIEWER_* trong .env),
 * chưa có bảng người dùng nên không thêm, khóa hay đổi vai trò trên giao diện (tránh nút giả).
 */
const ROLES = [
  {
    role: "admin",
    name: "Quản trị viên (Admin)",
    can: [
      "Xem mọi trang phân tích, dashboard Superset, Review Explorer, trợ lý AI",
      "Chạy cập nhật dữ liệu ngay (gọi n8n)",
      "Đổi trạng thái xử lý cảnh báo",
      "Vào trang Quản trị: nhật ký ETL, nguồn dữ liệu",
    ],
  },
  {
    role: "viewer",
    name: "Người xem (Viewer)",
    can: [
      "Xem mọi trang phân tích, dashboard Superset, Review Explorer, trợ lý AI",
      "Xem cảnh báo nhưng không đổi trạng thái",
      "Không vào được trang Quản trị",
    ],
  },
]

export default function NguoiDungTab() {
  const { user } = useAuth()

  return (
    <Panel title="Vai trò và quyền truy cập" subtitle="Tài khoản cấu hình ở máy chủ; đăng nhập bằng JWT, hết hạn theo AUTH_TOKEN_MINUTES">
      {user && (
        <div className="mb-4 flex items-center gap-2 rounded-xl border border-border bg-muted/40 p-3 text-xs">
          <UserRound size={16} className="text-indigo-600" />
          <span>
            Đang đăng nhập: <b>{user.username}</b> ({user.role === "admin" ? "Quản trị viên" : "Người xem"})
          </span>
        </div>
      )}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {ROLES.map((item) => (
          <div key={item.role} className="rounded-xl border border-border p-4 text-xs">
            <div className="mb-2 flex items-center gap-2">
              <span className={`grid size-8 place-items-center rounded-lg ${item.role === "admin" ? toneClass.brand : toneClass.muted}`}>
                <ShieldCheck size={16} />
              </span>
              <span className="font-semibold text-foreground">{item.name}</span>
            </div>
            <ul className="list-disc space-y-1 pl-5 text-muted-foreground">
              {item.can.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </Panel>
  )
}
