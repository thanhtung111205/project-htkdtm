import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"

import type { ChatChart as ChatChartData } from "@/services/chat"

const formatValue = (value: number, unit: string) =>
  `${value.toLocaleString("vi-VN", { maximumFractionDigits: 1 })}${unit}`

/** Biểu đồ nhỏ dưới câu trả lời của trợ lý: cột ngang cho xếp hạng, đường cho xu hướng theo tháng. */
export function ChatChart({ chart }: { chart: ChatChartData }) {
  const tick = { fontSize: 10, fill: "hsl(var(--muted-foreground))" }
  const tooltip = (
    <Tooltip
      formatter={(value) => formatValue(Number(value), chart.unit)}
      contentStyle={{ fontSize: 11, borderRadius: 8 }}
      cursor={{ fill: "hsl(var(--muted))" }}
    />
  )
  return (
    <figure className="mt-3 rounded-xl border border-border bg-background p-3" data-testid="chat-chart">
      <figcaption className="mb-2 text-[11px] font-semibold text-foreground">{chart.title}</figcaption>
      {chart.kind === "line" ? (
        <div className="h-48 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chart.points} margin={{ top: 6, right: 12, bottom: 0, left: -12 }}>
              <CartesianGrid stroke="hsl(var(--border))" strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="label" tick={tick} tickLine={false} axisLine={false} />
              <YAxis tick={tick} tickLine={false} axisLine={false} width={44} />
              {tooltip}
              <Line type="monotone" dataKey="value" name={chart.title} stroke="#4f46e5" strokeWidth={2} dot={{ r: 3 }} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="w-full" style={{ height: 24 + chart.points.length * 26 }}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chart.points} layout="vertical" margin={{ top: 0, right: 16, bottom: 0, left: 0 }}>
              <CartesianGrid stroke="hsl(var(--border))" strokeDasharray="3 3" horizontal={false} />
              <XAxis type="number" tick={tick} tickLine={false} axisLine={false} />
              <YAxis type="category" dataKey="label" tick={tick} tickLine={false} axisLine={false} width={150} interval={0} />
              {tooltip}
              <Bar dataKey="value" name={chart.title} radius={[0, 4, 4, 0]} barSize={14}>
                {chart.points.map((point) => (
                  <Cell key={point.label} fill={point.value < 0 ? "#f43f5e" : "#4f46e5"} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </figure>
  )
}
