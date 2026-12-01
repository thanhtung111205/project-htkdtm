import { useCallback, useEffect, useState } from "react"
import { Loader2, Pencil, Plus, Trash2, X } from "lucide-react"
import { toast } from "sonner"

import { Panel, toneClass } from "@/components/shared/common"
import { fetchPlatforms, type PlatformItem } from "@/services/api"
import {
  EVENT_LABEL,
  createEvent,
  deleteEvent,
  fetchEvents,
  updateEvent,
  type EventBody,
  type EventItem,
  type EventType,
} from "@/services/mo-rong"

const EMPTY: EventBody = {
  event_type: "cap_nhat",
  start_date: "",
  end_date: null,
  description: "",
  platform_name: null,
  needs_review: false,
}

/** Kiểm tra form sự kiện phía trình duyệt (cùng luật với API). Trả thông báo lỗi hoặc null. */
export function validateEvent(body: EventBody): string | null {
  if (!body.start_date) return "Cần ngày bắt đầu."
  if (body.end_date && body.end_date < body.start_date) return "Ngày kết thúc phải sau hoặc bằng ngày bắt đầu."
  if (body.description.trim().length < 3) return "Mô tả cần ít nhất 3 ký tự."
  return null
}

/** Tab Sự kiện (G13): thêm, sửa, xóa dw.dim_event để đối chiếu biến động cảm xúc (dashboard 4). */
export default function SuKienTab() {
  const [events, setEvents] = useState<EventItem[] | null>(null)
  const [platforms, setPlatforms] = useState<PlatformItem[]>([])
  const [form, setForm] = useState<EventBody>(EMPTY)
  const [editing, setEditing] = useState<number | null>(null)
  const [filter, setFilter] = useState<EventType | "">("")
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(() => {
    fetchEvents(filter ? { event_type: filter } : {})
      .then((r) => setEvents(r.data))
      .catch((err) => setError(err instanceof Error ? err.message : "Không tải được sự kiện"))
  }, [filter])

  useEffect(load, [load])
  useEffect(() => {
    fetchPlatforms().then(setPlatforms).catch(() => setPlatforms([]))
  }, [])

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    const problem = validateEvent(form)
    if (problem) {
      toast.error(problem)
      return
    }
    try {
      if (editing) await updateEvent(editing, form)
      else await createEvent(form)
      toast.success(editing ? "Đã sửa sự kiện" : "Đã thêm sự kiện")
      setForm(EMPTY)
      setEditing(null)
      load()
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không lưu được")
    }
  }

  const edit = (item: EventItem) => {
    setEditing(item.event_key)
    const { event_key: _key, ...body } = item
    setForm(body)
  }

  const remove = async (item: EventItem) => {
    if (!window.confirm(`Xóa sự kiện "${item.description}"?`)) return
    try {
      await deleteEvent(item.event_key)
      toast.success("Đã xóa")
      load()
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không xóa được")
    }
  }

  const input = "h-8 rounded-lg border border-border bg-background px-2 text-xs"

  return (
    <div className="flex flex-col gap-4">
      <Panel title={editing ? `Sửa sự kiện #${editing}` : "Thêm sự kiện"} subtitle="Sự kiện chung (mùa thi...) thì để trống nền tảng">
        <form onSubmit={submit} className="grid grid-cols-1 gap-2 md:grid-cols-6">
          <select aria-label="Loại sự kiện" className={input} value={form.event_type}
                  onChange={(e) => setForm({ ...form, event_type: e.target.value as EventType })}>
            {Object.entries(EVENT_LABEL).map(([k, v]) => (
              <option key={k} value={k}>{v}</option>
            ))}
          </select>
          <select aria-label="Nền tảng" className={input} value={form.platform_name ?? ""}
                  onChange={(e) => setForm({ ...form, platform_name: e.target.value || null })}>
            <option value="">Chung</option>
            {platforms.map((p) => (
              <option key={p.name} value={p.name}>{p.name}</option>
            ))}
          </select>
          <input aria-label="Ngày bắt đầu" type="date" className={input} value={form.start_date}
                 onChange={(e) => setForm({ ...form, start_date: e.target.value })} />
          <input aria-label="Ngày kết thúc" type="date" className={input} value={form.end_date ?? ""}
                 onChange={(e) => setForm({ ...form, end_date: e.target.value || null })} />
          <input aria-label="Mô tả" placeholder="Mô tả" className={`${input} md:col-span-2`} value={form.description}
                 onChange={(e) => setForm({ ...form, description: e.target.value })} />
          <label className="flex items-center gap-1.5 text-xs md:col-span-2">
            <input type="checkbox" checked={form.needs_review}
                   onChange={(e) => setForm({ ...form, needs_review: e.target.checked })} />
            Cần kiểm tra lại
          </label>
          <div className="flex gap-2 md:col-span-4 md:justify-end">
            {editing && (
              <button type="button" onClick={() => { setEditing(null); setForm(EMPTY) }}
                      className="flex h-8 items-center gap-1 rounded-lg border border-border px-3 text-xs">
                <X size={14} /> Hủy
              </button>
            )}
            <button type="submit" className="flex h-8 items-center gap-1 rounded-lg bg-indigo-600 px-3 text-xs font-semibold text-white">
              <Plus size={14} /> {editing ? "Lưu" : "Thêm"}
            </button>
          </div>
        </form>
      </Panel>

      <Panel
        title="Bảng sự kiện"
        subtitle={events ? `${events.length} sự kiện` : undefined}
        action={
          <select aria-label="Lọc loại sự kiện" className={input} value={filter} onChange={(e) => setFilter(e.target.value as EventType | "")}>
            <option value="">Mọi loại</option>
            {Object.entries(EVENT_LABEL).map(([k, v]) => (
              <option key={k} value={k}>{v}</option>
            ))}
          </select>
        }
      >
        {error && <p role="alert" className="text-xs text-destructive">{error}</p>}
        {!events && !error && <Loader2 className="mx-auto size-5 animate-spin text-muted-foreground" />}
        {events && (
          <div className="max-h-[480px] overflow-y-auto">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 bg-card">
                <tr className="text-[10px] uppercase text-muted-foreground">
                  <th className="pb-2">Loại</th>
                  <th>Nền tảng</th>
                  <th>Thời gian</th>
                  <th>Mô tả</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {events.map((ev) => (
                  <tr key={ev.event_key} className="border-t border-border">
                    <td className="py-2">
                      <span className={`rounded-full px-2 py-0.5 text-[10px] ${ev.event_type === "su_co" ? toneClass.negative : toneClass.brand}`}>
                        {EVENT_LABEL[ev.event_type]}
                      </span>
                      {ev.needs_review && <span className="ml-1 text-[10px] text-amber-600">cần kiểm tra</span>}
                    </td>
                    <td>{ev.platform_name ?? "Chung"}</td>
                    <td className="whitespace-nowrap text-muted-foreground">
                      {ev.start_date}{ev.end_date && ev.end_date !== ev.start_date ? ` → ${ev.end_date}` : ""}
                    </td>
                    <td className="max-w-[320px] truncate" title={ev.description ?? ""}>{ev.description}</td>
                    <td className="whitespace-nowrap text-right">
                      <button type="button" aria-label={`Sửa sự kiện ${ev.event_key}`} onClick={() => edit(ev)} className="p-1 text-muted-foreground hover:text-foreground">
                        <Pencil size={13} />
                      </button>
                      <button type="button" aria-label={`Xóa sự kiện ${ev.event_key}`} onClick={() => remove(ev)} className="p-1 text-muted-foreground hover:text-destructive">
                        <Trash2 size={13} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  )
}
