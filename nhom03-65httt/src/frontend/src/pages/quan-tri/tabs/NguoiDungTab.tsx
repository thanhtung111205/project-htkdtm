import { useCallback, useEffect, useState } from "react"
import { KeyRound, Loader2, ShieldCheck, UserRound } from "lucide-react"
import { toast } from "sonner"

import { useAuth } from "@/auth/AuthContext"
import { Panel, toneClass } from "@/components/shared/common"
import { fetchUsers, resetUserPassword, updateUser, type UserAccount, type UserList } from "@/services/mo-rong"

/**
 * Tab Người dùng (G13): tài khoản tự đăng ký (app.user_account) do Admin đổi vai trò, khóa/mở, đặt lại mật khẩu.
 * Hai tài khoản cấu hình trong .env hiện riêng, chỉ xem.
 */
export default function NguoiDungTab() {
  const { user } = useAuth()
  const [list, setList] = useState<UserList | null>(null)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(() => {
    fetchUsers()
      .then((data) => {
        setList(data)
        setError(null)
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Không tải được danh sách người dùng"))
  }, [])

  useEffect(load, [load])

  const patch = async (account: UserAccount, body: { role?: "admin" | "viewer"; is_active?: boolean }) => {
    try {
      await updateUser(account.user_id, body)
      toast.success(`Đã cập nhật ${account.username}`)
      load()
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không cập nhật được")
    }
  }

  const reset = async (account: UserAccount) => {
    const password = window.prompt(`Mật khẩu mới cho ${account.username} (từ 8 ký tự, có chữ và số):`)
    if (!password) return
    try {
      await resetUserPassword(account.user_id, password)
      toast.success("Đã đặt lại mật khẩu")
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không đặt lại được")
    }
  }

  return (
    <Panel title="Người dùng và phân quyền" subtitle="Tài khoản tự đăng ký luôn là Người xem; Admin nâng quyền hoặc khóa tại đây">
      {user && (
        <div className="mb-4 flex items-center gap-2 rounded-xl border border-border bg-muted/40 p-3 text-xs">
          <UserRound size={16} className="text-indigo-600" />
          <span>
            Đang đăng nhập: <b>{user.username}</b> ({user.role === "admin" ? "Quản trị viên" : "Người xem"})
          </span>
        </div>
      )}
      {error && <p role="alert" className="mb-3 text-xs text-destructive">{error}</p>}
      {!list && !error && <Loader2 className="mx-auto size-5 animate-spin text-muted-foreground" />}
      {list && (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-left text-xs">
            <thead>
              <tr className="text-[10px] uppercase tracking-wider text-muted-foreground">
                <th className="pb-3">Tài khoản</th>
                <th className="pb-3">Vai trò</th>
                <th className="pb-3">Trạng thái</th>
                <th className="pb-3">Đăng nhập gần nhất</th>
                <th className="pb-3" />
              </tr>
            </thead>
            <tbody>
              {list.env_accounts.map((a) => (
                <tr key={`env-${a.username}`} className="border-t border-border">
                  <td className="py-3 font-semibold">
                    {a.username} <span className="ml-1 text-[10px] font-normal text-muted-foreground">(cấu hình máy chủ)</span>
                  </td>
                  <td>
                    <span className={`rounded-full px-2 py-0.5 text-[10px] ${a.role === "admin" ? toneClass.brand : toneClass.muted}`}>
                      {a.role === "admin" ? "Quản trị viên" : "Người xem"}
                    </span>
                  </td>
                  <td className="text-muted-foreground">Luôn hoạt động</td>
                  <td>–</td>
                  <td />
                </tr>
              ))}
              {list.data.map((a) => (
                <tr key={a.user_id} className="border-t border-border">
                  <td className="py-3">
                    <div className="font-semibold">{a.username}</div>
                    <div className="text-[10px] text-muted-foreground">{[a.full_name, a.email].filter(Boolean).join(" · ")}</div>
                  </td>
                  <td>
                    <select
                      aria-label={`Vai trò ${a.username}`}
                      value={a.role}
                      onChange={(e) => patch(a, { role: e.target.value as "admin" | "viewer" })}
                      className="h-7 rounded-md border border-border bg-background px-1.5 text-[11px]"
                    >
                      <option value="viewer">Người xem</option>
                      <option value="admin">Quản trị viên</option>
                    </select>
                  </td>
                  <td>
                    <button
                      type="button"
                      onClick={() => patch(a, { is_active: !a.is_active })}
                      className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${a.is_active ? toneClass.positive : toneClass.negative}`}
                    >
                      {a.is_active ? "Hoạt động · khóa" : "Đã khóa · mở"}
                    </button>
                  </td>
                  <td className="text-muted-foreground">
                    {a.last_login_at ? new Date(a.last_login_at).toLocaleString("vi-VN") : "chưa đăng nhập"}
                  </td>
                  <td>
                    <button
                      type="button"
                      onClick={() => reset(a)}
                      className="flex items-center gap-1 rounded-md border border-border px-2 py-1 text-[10px]"
                    >
                      <KeyRound size={12} /> Đặt lại mật khẩu
                    </button>
                  </td>
                </tr>
              ))}
              {list.data.length === 0 && (
                <tr>
                  <td colSpan={5} className="py-4 text-center text-muted-foreground">
                    Chưa có tài khoản tự đăng ký (trang /dang-ky).
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
      <div className="mt-4 flex items-start gap-2 rounded-xl bg-muted/40 p-3 text-[11px] text-muted-foreground">
        <ShieldCheck size={14} className="mt-0.5 shrink-0 text-indigo-600" />
        Quản trị viên: mọi trang, nút Cập nhật dữ liệu, đổi trạng thái cảnh báo, trang Quản trị. Người xem: các trang phân
        tích, theo dõi nền tảng riêng, không vào Quản trị.
      </div>
    </Panel>
  )
}
