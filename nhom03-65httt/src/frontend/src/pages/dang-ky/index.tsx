import React, { useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import { AlertCircle, CheckCircle2, GraduationCap, Loader2, UserPlus } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { registerAccount } from "@/services/mo-rong"

const USERNAME_RE = /^[a-z0-9_.]{3,40}$/

/** Kiểm tra phía trình duyệt, cùng luật với API (POST /api/v1/auth/register). Trả thông báo lỗi hoặc null. */
export function validateRegister(form: { username: string; password: string; confirm: string; email: string }): string | null {
  if (!USERNAME_RE.test(form.username.trim().toLowerCase()))
    return "Tên đăng nhập 3 đến 40 ký tự, chỉ gồm chữ thường không dấu, số, dấu chấm hoặc gạch dưới."
  if (form.password.length < 8 || !/[A-Za-zÀ-ỹ]/.test(form.password) || !/\d/.test(form.password))
    return "Mật khẩu cần ít nhất 8 ký tự, có cả chữ và số."
  if (form.password !== form.confirm) return "Mật khẩu nhập lại không khớp."
  if (form.email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(form.email)) return "Email không hợp lệ."
  return null
}

export default function DangKyPage() {
  const navigate = useNavigate()
  const [form, setForm] = useState({ username: "", full_name: "", email: "", password: "", confirm: "" })
  const [error, setError] = useState<string | null>(null)
  const [done, setDone] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  const update = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm((f) => ({ ...f, [key]: e.target.value }))

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    const problem = validateRegister(form)
    if (problem) {
      setError(problem)
      return
    }
    try {
      setLoading(true)
      const account = await registerAccount({
        username: form.username.trim().toLowerCase(),
        password: form.password,
        full_name: form.full_name.trim() || undefined,
        email: form.email.trim() || undefined,
      })
      setDone(account.username)
    } catch (err) {
      setError(err instanceof Error ? err.message : "Đăng ký thất bại.")
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex min-h-svh items-center justify-center bg-muted/30 p-4">
      <Card className="w-full max-w-md shadow-sm">
        <CardHeader className="space-y-1 text-center">
          <div className="mx-auto mb-2 grid size-11 place-items-center rounded-xl bg-indigo-600 text-white">
            <GraduationCap size={22} />
          </div>
          <CardTitle className="text-xl">Đăng ký tài khoản EduVision BI</CardTitle>
          <CardDescription>Tài khoản mới có vai trò Người xem; Quản trị viên có thể nâng quyền sau.</CardDescription>
        </CardHeader>
        <CardContent>
          {done ? (
            <div role="status" className="flex flex-col items-center gap-3 py-4 text-center text-sm">
              <CheckCircle2 className="size-10 text-emerald-600" />
              <p>
                Đã tạo tài khoản <b>{done}</b>. Bạn có thể đăng nhập ngay.
              </p>
              <Button onClick={() => navigate("/login")}>Đến trang đăng nhập</Button>
            </div>
          ) : (
            <form onSubmit={submit} className="space-y-3" noValidate>
              <div className="space-y-1.5">
                <Label htmlFor="reg-username">Tên đăng nhập</Label>
                <Input id="reg-username" autoComplete="username" value={form.username} onChange={update("username")} placeholder="vd: nguyen.van.a" />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="reg-name">Họ tên (không bắt buộc)</Label>
                <Input id="reg-name" value={form.full_name} onChange={update("full_name")} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="reg-email">Email (không bắt buộc)</Label>
                <Input id="reg-email" type="email" value={form.email} onChange={update("email")} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="reg-password">Mật khẩu</Label>
                <Input id="reg-password" type="password" autoComplete="new-password" value={form.password} onChange={update("password")} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="reg-confirm">Nhập lại mật khẩu</Label>
                <Input id="reg-confirm" type="password" autoComplete="new-password" value={form.confirm} onChange={update("confirm")} />
              </div>
              {error && (
                <div role="alert" className="flex items-start gap-2 rounded-lg border border-destructive/30 bg-destructive/10 p-2.5 text-xs text-destructive">
                  <AlertCircle className="mt-0.5 size-3.5 shrink-0" /> {error}
                </div>
              )}
              <Button type="submit" className="w-full gap-2" disabled={loading}>
                {loading ? <Loader2 className="size-4 animate-spin" /> : <UserPlus className="size-4" />}
                Đăng ký
              </Button>
            </form>
          )}
        </CardContent>
        <CardFooter className="justify-center text-xs text-muted-foreground">
          Đã có tài khoản?&nbsp;
          <Link to="/login" className="font-semibold text-indigo-600 hover:underline">
            Đăng nhập
          </Link>
        </CardFooter>
      </Card>
    </div>
  )
}
