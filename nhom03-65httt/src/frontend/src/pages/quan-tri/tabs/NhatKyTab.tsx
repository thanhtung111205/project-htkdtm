import { MockNotice, Panel } from "@/components/shared/common"
import { activityLog } from "@/services/mock-data"

/**
 * Tab Nhật ký: CHỖ GIỮ của Ngọc Anh (A2, hạn 05/12).
 * Thay toàn bộ nội dung tệp này bằng dữ liệu thật từ dw.etl_run_log và dw.data_quality_log
 * (GET /api/v1/admin/etl-runs, /admin/etl-runs/summary, /admin/data-quality).
 * Giữ nguyên: export default một component không nhận prop. Không sửa quan-tri/index.tsx.
 */
export default function NhatKyTab() {
  return (
    <Panel title="Nhật ký hoạt động" subtitle="Dữ liệu minh họa, chờ API nhật ký ETL (A2)" action={<MockNotice />}>
      <div className="flex flex-col">
        {activityLog.map((entry, index) => (
          <div key={entry.text} className="flex gap-3 border-t border-border py-4 first:border-0">
            <span className={`mt-1 size-2 rounded-full ${index === 0 ? "bg-indigo-500" : index === 1 ? "bg-emerald-500" : "bg-slate-300"}`} />
            <div className="flex-1 text-xs text-foreground/80">
              {entry.text}
              <div className="mt-1 text-[10px] text-muted-foreground">{entry.time}</div>
            </div>
          </div>
        ))}
      </div>
    </Panel>
  )
}
