import { MockNotice, Panel, toneClass } from "@/components/shared/common"
import { etlSources } from "@/services/mock-data"

/**
 * Tab Nguồn dữ liệu: CHỖ GIỮ của Ngọc Anh (A3, hạn 06/12).
 * Thay toàn bộ nội dung tệp này bằng dữ liệu thật từ GET /api/v1/admin/sources (sources.py);
 * nút "Chạy lại" gọi triggerRefresh({ only: [platform] }) trong services/api.ts (A1 của Tùng).
 * Giữ nguyên: export default một component không nhận prop. Không sửa quan-tri/index.tsx.
 */
const statusTone: Record<string, string> = {
  "Thành công": toneClass.positive,
  "Đang chạy": toneClass.info,
  "Cảnh báo": toneClass.neutral,
}

export default function NguonDuLieuTab() {
  return (
    <Panel title="Bộ thu thập dữ liệu" subtitle="Dữ liệu minh họa, chờ API sources.py (A3)" action={<MockNotice />}>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[620px] text-left text-xs">
          <thead>
            <tr className="text-[10px] uppercase tracking-wider text-muted-foreground">
              <th className="pb-3 font-medium">Nguồn</th>
              <th className="pb-3 font-medium">Trạng thái</th>
              <th className="pb-3 font-medium">Lần chạy gần nhất</th>
              <th className="pb-3 font-medium">Bản ghi</th>
            </tr>
          </thead>
          <tbody>
            {etlSources.map((row) => (
              <tr key={row.name} className="border-t border-border">
                <td className="py-4 font-semibold text-foreground">{row.name}</td>
                <td>
                  <span className={`rounded-full px-2 py-1 text-[9px] ${statusTone[row.status] ?? toneClass.muted}`}>{row.status}</span>
                </td>
                <td className="text-muted-foreground">{row.time}</td>
                <td>{row.count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  )
}
