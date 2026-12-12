import { useState } from "react"
import { Link } from "react-router-dom"
import { ArrowRight, FlaskConical, HelpCircle } from "lucide-react"
import { Bar, BarChart, CartesianGrid, Cell, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"

import { PageHeading, Panel } from "@/components/shared/common"

type TabId = "e1" | "e2" | "e3" | "e4"

const TABS: { id: TabId; label: string }[] = [
  { id: "e1", label: "E1 · Mô hình M1 & M2" },
  { id: "e2", label: "E2 & Q6 · Lệch pha sao" },
  { id: "e3", label: "E3 · Google Trends & Store" },
  { id: "e4", label: "E4 · Dự báo M3" },
]

/** Số liệu chuẩn từ docs/bao_cao_ky_thuat.md (mục 6.1, đo trên 1.144 dòng tập vàng người gán, kappa = 0,789). */
const E1_MODELS = [
  { name: "LLM zero-shot", macroF1: 0.751, accuracy: 0.809, neg: 0.879, neu: 0.52, pos: 0.853 },
  { name: "PhoBERT M1 (đang dùng)", macroF1: 0.677, accuracy: 0.758, neg: 0.838, neu: 0.366, pos: 0.827 },
  { name: "TF-IDF + LR (baseline)", macroF1: 0.659, accuracy: 0.727, neg: 0.807, neu: 0.396, pos: 0.775 },
  { name: "TF-IDF + UIT-VSFC", macroF1: 0.632, accuracy: 0.701, neg: 0.785, neu: 0.351, pos: 0.76 },
]

/** Số liệu M2 ABSA từ docs/bao_cao_ky_thuat.md (mục 6.2). */
const M2_ASPECTS = [
  { aspect: "Kỹ thuật", phobert: 0.828, keyword: 0.597 },
  { aspect: "Học thuật", phobert: 0.77, keyword: 0.323 },
  { aspect: "CSKH", phobert: 0.752, keyword: 0.566 },
  { aspect: "Giá", phobert: 0.859, keyword: 0.525 },
]

/** Số liệu E2 từ docs/thi_nghiem_e2.md (99 cặp sự kiện x nền tảng). */
const E2_COMPARE = [
  { metric: "Cặp có tín hiệu (/99)", rating: 45, sentiment: 79 },
  { metric: "Chỉ số báo sớm hơn (cặp)", rating: 2, sentiment: 12 },
  { metric: "Độ trễ trung bình (ngày)", rating: 5.4, sentiment: 4.0 },
]

/** Tỷ lệ lệch pha theo nền tảng (Q6, 27.697 đánh giá có số sao). */
const Q6_MISMATCH = [
  { platform: "DUOLINGO", pct: 8.3, highStarNeg: 291, lowStarPos: 34 },
  { platform: "Khan Academy", pct: 8.2, highStarNeg: 61, lowStarPos: 24 },
  { platform: "MONKEY", pct: 7.9, highStarNeg: 199, lowStarPos: 77 },
  { platform: "HOCMAI", pct: 7.3, highStarNeg: 159, lowStarPos: 33 },
  { platform: "ELSA Speak", pct: 6.7, highStarNeg: 202, lowStarPos: 34 },
  { platform: "Busuu", pct: 6.0, highStarNeg: 142, lowStarPos: 12 },
  { platform: "Quizlet", pct: 5.8, highStarNeg: 183, lowStarPos: 20 },
  { platform: "VUIHOC", pct: 5.7, highStarNeg: 158, lowStarPos: 40 },
  { platform: "Memrise", pct: 5.5, highStarNeg: 174, lowStarPos: 19 },
]

/** Số liệu E3(b) từ docs/thi_nghiem_e3.md (tương quan Spearman với Google Trends). */
const E3_TRENDS = [
  { platform: "Khan Academy", rho: 0.879, months: 41, sig: true },
  { platform: "MONKEY", rho: 0.78, months: 73, sig: true },
  { platform: "Quizlet", rho: 0.726, months: 49, sig: true },
  { platform: "VUIHOC", rho: 0.672, months: 58, sig: true },
  { platform: "HOCMAI", rho: 0.539, months: 68, sig: true },
  { platform: "Memrise", rho: 0.434, months: 78, sig: true },
  { platform: "Busuu", rho: 0.428, months: 94, sig: true },
  { platform: "ELSA Speak", rho: 0.398, months: 45, sig: true },
  { platform: "DUOLINGO", rho: 0.123, months: 36, sig: false },
]

/** Số liệu E4 từ docs/bao_cao_ky_thuat.md (mục 6.3, 129 điểm walk-forward). */
const E4_FORECAST = [
  { model: "C1 (không cảm xúc)", mae: 27.03, rmse: 32.64, dirAcc: 64.3 },
  { model: "C2 (có cảm xúc M3)", mae: 13.58, rmse: 18.18, dirAcc: 63.6 },
  { model: "Baseline TB trượt 3 kỳ", mae: 13.87, rmse: 18.72, dirAcc: 63.6 },
]

const QUESTIONS: { code: string; text: string; to: string; page: string }[] = [
  { code: "Q1", text: "Nền tảng nào được đánh giá tốt nhất, xu hướng ra sao?", to: "/tong-quan", page: "Tổng quan" },
  { code: "Q2", text: "Khía cạnh nào gây phản hồi tiêu cực nhiều nhất?", to: "/khia-canh", page: "Khía cạnh" },
  { code: "Q3", text: "Mỗi nền tảng mạnh, yếu ở khía cạnh nào so với đối thủ?", to: "/so-sanh", page: "So sánh" },
  { code: "Q4", text: "Cảm xúc thay đổi ra sao sau cập nhật, khuyến mãi, mùa thi?", to: "/dashboard", page: "Dashboard 4" },
  { code: "Q5", text: "Khi nào cần can thiệp, kỳ tới xu hướng ra sao?", to: "/xu-huong", page: "Xu hướng & Cảnh báo" },
  { code: "Q6", text: "Số sao có phản ánh đúng nội dung đánh giá không?", to: "/review-explorer", page: "Review Explorer" },
]

export default function ThiNghiemPage() {
  const [tab, setTab] = useState<TabId>("e1")

  return (
    <>
      <PageHeading
        eyebrow="KIỂM CHỨNG KHOA HỌC DỮ LIỆU"
        title="Thí nghiệm E1–E4 & Câu hỏi Q1–Q6"
        description="Tổng hợp trực quan kết quả thực nghiệm mô hình (E1–E4) và bản đồ truy vấn 6 câu hỏi kinh doanh BI."
      />

      <Panel
        title="Bản đồ 6 câu hỏi kinh doanh (Q1–Q6)"
        subtitle="Bấm vào từng câu hỏi để mở trang trực quan hóa tương ứng"
      >
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
          {QUESTIONS.map((q) => (
            <Link
              key={q.code}
              to={q.to}
              className="group flex items-start justify-between gap-3 rounded-xl border border-border bg-muted/20 p-3.5 transition hover:border-indigo-300 hover:bg-indigo-500/5"
            >
              <div>
                <div className="flex items-center gap-1.5 text-xs font-semibold text-indigo-600">
                  <HelpCircle size={13} />
                  <span>{q.code}</span>
                  <span className="text-[10px] font-normal text-muted-foreground">· {q.page}</span>
                </div>
                <p className="mt-1 text-xs leading-relaxed text-foreground">{q.text}</p>
              </div>
              <ArrowRight size={14} className="mt-0.5 shrink-0 text-muted-foreground transition group-hover:translate-x-0.5 group-hover:text-indigo-600" />
            </Link>
          ))}
        </div>
      </Panel>

      <div className="mt-6 mb-4 flex flex-wrap items-center gap-2">
        {TABS.map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            className={`inline-flex items-center gap-1.5 rounded-full border px-3.5 py-1.5 text-xs font-medium transition ${
              tab === t.id
                ? "border-indigo-600 bg-indigo-600 text-white"
                : "border-border bg-card text-muted-foreground hover:border-indigo-300 hover:text-foreground"
            }`}
          >
            <FlaskConical size={13} />
            {t.label}
          </button>
        ))}
      </div>

      {tab === "e1" && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          <Panel
            title="E1 · So sánh mô hình cảm xúc M1 (macro-F1)"
            subtitle="Đo trên 1.144 đánh giá tập vàng do 5 người gán (kappa = 0,789)"
          >
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={E1_MODELS} layout="vertical" margin={{ top: 8, right: 20, left: 20, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis type="number" domain={[0, 1]} tick={{ fontSize: 11 }} />
                  <YAxis dataKey="name" type="category" width={145} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="macroF1" name="macro-F1" fill="#4f46e5" radius={[0, 4, 4, 0]} />
                  <Bar dataKey="accuracy" name="Độ chính xác" fill="#10b981" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <p className="mt-2 text-xs text-muted-foreground">
              PhoBERT (0,677) vượt TF-IDF baseline (0,659) nhưng thấp hơn LLM zero-shot (0,751) do lớp trung tính khó phân biệt (F1 0,366). Thêm UIT-VSFC làm giảm F1 xuống 0,632.
            </p>
          </Panel>

          <Panel
            title="M2 · Nhận diện 4 khía cạnh ABSA (macro-F1)"
            subtitle="PhoBERT đa nhãn đạt 0,802 vượt trội baseline từ khóa (0,503)"
          >
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={M2_ASPECTS} margin={{ top: 8, right: 16, left: -10, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="aspect" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 1]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="phobert" name="M2 PhoBERT" fill="#6366f1" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="keyword" name="Baseline từ khóa" fill="#cbd5e1" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <p className="mt-2 text-xs text-muted-foreground">
              M2 PhoBERT vượt baseline ở cả 4 khía cạnh (Giá 0,859; Kỹ thuật 0,828; Học thuật 0,770; CSKH 0,752).
            </p>
          </Panel>
        </div>
      )}

      {tab === "e2" && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          <Panel
            title="E2 · Độ nhạy quanh sự kiện: Số sao vs Sentiment Index"
            subtitle="99 cặp sự kiện × nền tảng (cửa sổ ±14 ngày)"
          >
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={E2_COMPARE} margin={{ top: 8, right: 16, left: -10, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="metric" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="sentiment" name="Sentiment Index (M1)" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="rating" name="Số sao trung bình" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <p className="mt-2 text-xs text-muted-foreground">
              Sentiment Index phát hiện biến động ở 79/99 cặp (số sao chỉ 45/99) và phát hiện sớm hơn trung bình 1,4 ngày (4,0 vs 5,4 ngày).
            </p>
          </Panel>

          <Panel
            title="Q6 · Tỷ lệ lệch pha giữa số sao và nội dung (%)"
            subtitle="Trung bình toàn kho: 6,7% (1.569 sao cao chê · 293 sao thấp khen)"
          >
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={Q6_MISMATCH} margin={{ top: 8, right: 16, left: -10, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="platform" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="pct" name="Tỷ lệ lệch pha (%)" fill="#e11d48" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <p className="mt-2 text-xs text-muted-foreground">
              Ở mức 4 sao có tới 22,2% nội dung mang sắc thái tiêu cực — lý do BHI phải kết hợp cả số sao lẫn cảm xúc M1.
            </p>
          </Panel>
        </div>
      )}

      {tab === "e3" && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          <Panel
            title="E3(b) · Tương quan Spearman với Google Trends"
            subtitle="8/9 nền tảng tương quan dương có ý nghĩa thống kê (p < 0,01)"
          >
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={E3_TRENDS} layout="vertical" margin={{ top: 8, right: 20, left: 10, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis type="number" domain={[0, 1]} tick={{ fontSize: 11 }} />
                  <YAxis dataKey="platform" type="category" width={100} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="rho" name="Spearman rho" radius={[0, 4, 4, 0]}>
                    {E3_TRENDS.map((entry) => (
                      <Cell key={entry.platform} fill={entry.sig ? "#4f46e5" : "#94a3b8"} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
            <p className="mt-2 text-xs text-muted-foreground">
              Khan Academy (+0,88), MONKEY (+0,78), Quizlet (+0,73) đồng pha mạnh; DUOLINGO (+0,12, p = 0,48) do thương hiệu đã bão hòa tìm kiếm quanh năm.
            </p>
          </Panel>

          <Panel
            title="E3(a) · Đối chiếu mẫu thu thập với điểm sao cửa hàng"
            subtitle="Đo trên 30.209 đánh giá so với app_info.csv"
          >
            <div className="space-y-3 text-xs leading-relaxed text-foreground">
              <div className="rounded-xl border border-border bg-muted/30 p-3.5">
                <div className="font-semibold text-indigo-600">16/18 cặp nền tảng–cửa hàng lệch âm</div>
                <p className="mt-1 text-muted-foreground">
                  Điểm sao trung bình trong mẫu thấp hơn điểm công bố toàn thời gian trên store từ <strong>−0,04</strong> đến <strong>−1,97 sao</strong>.
                </p>
              </div>
              <div className="rounded-xl border border-border bg-muted/30 p-3.5">
                <div className="font-semibold text-rose-600">Lệch mạnh nhất: ELSA Speak App Store (−1,97 sao)</div>
                <p className="mt-1 text-muted-foreground">
                  Mẫu thu thập đạt <strong>2,77</strong> so với <strong>4,74 sao</strong> công bố (tiếp theo là HOCMAI −1,23 và Quizlet −1,20).
                </p>
              </div>
              <div className="rounded-xl border border-border bg-muted/30 p-3.5">
                <div className="font-semibold text-emerald-700">Hàm ý BI</div>
                <p className="mt-1 text-muted-foreground">
                  Điểm store tích lũy lịch sử nhiều năm nên chậm phản ánh lỗi mới; mẫu gần đây nhạy hơn với sự cố vận hành hiện tại.
                </p>
              </div>
            </div>
          </Panel>
        </div>
      )}

      {tab === "e4" && (
        <Panel
          title="E4 · Đánh giá mô hình dự báo M3 (Walk-forward, 129 điểm)"
          subtitle="Đặc trưng cảm xúc giảm một nửa sai số MAE (27,03 → 13,58)"
        >
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={E4_FORECAST} margin={{ top: 8, right: 16, left: -10, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="model" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="mae" name="MAE (thấp hơn tốt hơn)" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="rmse" name="RMSE (thấp hơn tốt hơn)" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="flex flex-col justify-between gap-3 text-xs">
              <div className="space-y-2 rounded-xl border border-border bg-muted/30 p-4">
                <p><strong>C1 → C2:</strong> Khi thêm đặc trưng cảm xúc các kỳ trước, MAE giảm từ <strong>27,03</strong> xuống <strong>13,58</strong>.</p>
                <p><strong>So với baseline:</strong> M3 (13,58) chỉ nhỉnh hơn trung bình trượt 3 kỳ (13,87) rất nhẹ — báo cáo trung thực theo đề cương.</p>
                <p><strong>Tỷ lệ đúng chiều:</strong> Đạt <strong>63,6%</strong>.</p>
              </div>
              <Link
                to="/xu-huong"
                className="inline-flex w-fit items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white transition hover:bg-indigo-700"
              >
                Xem biểu đồ dự báo theo từng nền tảng ở trang Xu hướng
                <ArrowRight size={14} />
              </Link>
            </div>
          </div>
        </Panel>
      )}
    </>
  )
}
