"""Chatbot tầng 2 (D7): LLM tự chọn công cụ truy vấn kho, rồi viết câu trả lời tiếng Việt từ kết quả công cụ.

Nguyên tắc chống bịa số:
1. LLM KHÔNG viết SQL. Nó chỉ gọi các công cụ dưới đây; mỗi công cụ là một truy vấn có tham số của tầng 1
   (app/services/chatbot.py, lớp Store) chạy trên kết nối chỉ đọc.
2. Tối đa MAX_TOOL_STEPS lượt gọi công cụ cho mỗi câu hỏi.
3. Sau khi LLM trả lời, mọi con số trong câu trả lời được đối chiếu với số trong kết quả công cụ (verify_numbers).
   Có số không truy được nguồn thì bỏ câu trả lời LLM, dùng câu trả lời tầng 1.
4. LLM lỗi, hết hạn mức, hoặc chưa cấu hình khóa: dùng tầng 1. Người dùng luôn nhận được câu trả lời.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Callable

import psycopg

from app.services.chatbot import (
    EXPLAIN, GROUPS, METRIC_LABEL, MIN_SAMPLE, ChatResult, Period, Responder, Store, _add_months, fold, has, make_chart,
    metric_points, parse_period, pick_quotes,
)
from app.services.llm import LLMChain, LLMUnavailable
from app.services.text_to_sql import ROW_LIMIT, SCHEMA_DOC, run_readonly, validate_sql

MAX_TOOL_STEPS = 4
TIME_BUDGET_SECONDS = 25.0  # tổng thời gian cho phần LLM; quá thì trả lời bằng tầng 1
METRICS = ["sentiment_index", "negative_rate", "avg_rating", "bhi", "new_review_count"]
EXPLAIN_TOPICS = {
    "sentiment_index": "sentiment index",
    "bhi": "bhi",
    "lech_pha": "lech pha",
    "canh_bao": "canh bao",
    "du_bao_m3": "du bao",
    "mo_hinh_m1": "phobert",
    "mo_hinh_m4": "m4",
}
# Câu hỏi nhắc rõ tháng đang diễn ra thì mới được dùng tháng chưa kết thúc.
CURRENT_MONTH_KW = ("thang nay", "hien tai", "hom nay", "tuan nay", "dang dien ra")

SYSTEM_PROMPT = """Bạn là trợ lý phân tích của hệ thống EduVision BI: đánh giá của người học về 9 nền tảng học trực tuyến
(trong nước: ELSA Speak, VUIHOC, HOCMAI, MONKEY; quốc tế: DUOLINGO, Busuu, Khan Academy, Memrise, Quizlet).
Hôm nay là {today}. Tháng gần nhất đã kết thúc có dữ liệu: {latest_complete}. Tháng có dữ liệu mới nhất: {latest_data}
(chưa kết thúc, số liệu còn thiếu; chỉ dùng khi người dùng hỏi rõ "tháng này" hoặc đúng tháng đó).

Quy tắc bắt buộc:
- CHỈ dùng số liệu có trong kết quả công cụ. Không tự tính thêm, không ước lượng, không dùng hiểu biết bên ngoài.
  Nếu cần số mà công cụ không trả về, nói rõ là hệ thống chưa có số liệu đó.
- Luôn nêu kỳ thời gian và số đánh giá đi kèm. Nền tảng có dưới {min_sample} đánh giá trong kỳ thì ghi "ít mẫu".
- Tỷ lệ tiêu cực ghi dạng phần trăm (dùng trường negative_rate_pct). Sentiment Index thang -100 đến 100, BHI thang 0 đến 100.
- Câu hỏi không có kỳ thời gian thì dùng tháng gần nhất đã kết thúc; khi đó có thể bỏ trống start_month, end_month.
- Hỏi người học phàn nàn về chuyện gì, vấn đề hay chủ đề nào nổi cộm: dùng negative_topics. Hỏi về một khía cạnh cụ thể
  (giá, lỗi kỹ thuật, nội dung học, chăm sóc khách hàng) hoặc so sánh theo nền tảng: dùng aspect_sentiment.
- Khi trả lời về chủ đề phàn nàn, trích nguyên văn 1 đến 2 câu trong danh_gia_mau làm ví dụ (đặt trong ngoặc kép “...”,
  ghi nền tảng). Chỉ trích đúng câu có trong kết quả công cụ, không tự viết ra câu trích.
- Câu hỏi ngoài phạm vi (không về nền tảng học trực tuyến, chỉ số, cảnh báo, dự báo, sự kiện, báo chí): từ chối ngắn gọn.
- Trả lời tiếng Việt, ngắn gọn, tối đa 6 câu hoặc một danh sách ngắn; được dùng **đậm** cho tên nền tảng.
- Không nhắc tên công cụ hay tên trường dữ liệu kỹ thuật (như negative_rate_pct). Số thập phân viết dấu phẩy (38,9),
  hàng nghìn viết dấu chấm (1.253), giữ đúng số chữ số như kết quả công cụ (làm tròn 1 chữ số thập phân)."""


def _fn(name: str, description: str, properties: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": properties, "required": required or []}}}


MONTH = {"type": "string", "description": "Tháng dạng YYYY-MM"}
PLATFORM = {"type": "string", "description": "Tên nền tảng đúng như danh sách trong hướng dẫn"}

TOOLS: list[dict[str, Any]] = [
    _fn("data_coverage", "Phạm vi dữ liệu: tổng số đánh giá, ngày đầu, ngày cuối, danh sách nền tảng và nhóm.", {}),
    _fn("platform_metrics", "Chỉ số của một hoặc nhiều nền tảng trong một kỳ (gộp theo số đánh giá): số đánh giá, "
        "Sentiment Index, tỷ lệ tiêu cực, số sao trung bình, BHI.",
        {"platforms": {"type": "array", "items": PLATFORM}, "start_month": MONTH, "end_month": MONTH},
        ["platforms"]),
    _fn("rank_platforms", "Xếp hạng các nền tảng theo một chỉ số trong một kỳ, chỉ xét nền tảng đủ mẫu.",
        {"metric": {"type": "string", "enum": METRICS}, "start_month": MONTH, "end_month": MONTH,
         "group": {"type": "string", "enum": list(GROUPS)}, "ascending": {"type": "boolean"}},
        ["metric"]),
    _fn("monthly_trend", "Chuỗi chỉ số theo tháng của một nền tảng (tối đa 36 tháng, kết thúc ở until_month).",
        {"platform": PLATFORM, "months": {"type": "integer", "minimum": 1, "maximum": 36}, "until_month": MONTH},
        ["platform"]),
    _fn("compare_groups", "So sánh nhóm nền tảng trong nước và quốc tế trong một kỳ (mặc định 12 tháng gần nhất).",
        {"start_month": MONTH, "end_month": MONTH}),
    _fn("forecast", "Dự báo M3 tháng kế tiếp của một nền tảng: Sentiment Index và tỷ lệ tiêu cực, kèm khoảng tin cậy.",
        {"platform": PLATFORM}, ["platform"]),
    _fn("open_alerts", "Cảnh báo đang mở (quy tắc N4), có hành động đề xuất và bộ phận phụ trách.",
        {"platform": PLATFORM}),
    _fn("events", "Sự kiện đã ghi nhận: cập nhật, khuyến mãi, mùa thi, sự cố.",
        {"platform": PLATFORM, "event_type": {"type": "string", "enum": ["cap_nhat", "khuyen_mai", "mua_thi", "su_co"]},
         "start_month": MONTH, "end_month": MONTH}),
    _fn("news_sentiment", "Số bài báo và phân bố cảm xúc tiêu đề báo theo nền tảng.",
        {"platform": PLATFORM, "group": {"type": "string", "enum": list(GROUPS)}}),
    _fn("aspect_sentiment", "Số lượt nhắc và tỷ lệ tiêu cực theo khía cạnh (Technical = kỹ thuật, Academic = nội dung học, "
        "Customer Service = chăm sóc khách hàng, Pricing = giá) từ mô hình M2, cho một nền tảng hoặc toàn bộ, trong một kỳ "
        "(mặc định 12 tháng gần nhất). Dùng cho câu hỏi về phàn nàn giá, lỗi, nội dung, hỗ trợ.",
        {"platform": PLATFORM, "start_month": MONTH, "end_month": MONTH}),
    _fn("negative_topics", "Chủ đề phàn nàn của người học từ mô hình M4 (phân cụm các đánh giá tiếng Việt bị M1 gán tiêu cực): "
        "tên chủ đề, số đánh giá, tỷ lệ, từ khóa. Kết quả chung cho cả 9 nền tảng, không tách theo nền tảng hay theo tháng.",
        {}),
    _fn("explain_metric", "Định nghĩa và cách tính một chỉ số hoặc mô hình của hệ thống.",
        {"topic": {"type": "string", "enum": list(EXPLAIN_TOPICS)}}, ["topic"]),
]


# Công cụ Text-to-SQL chỉ đọc (I1): chỉ đưa cho LLM khi máy chủ bật chat_sql.
SQL_TOOL: dict[str, Any] = _fn(
    "query_warehouse",
    "Chạy MỘT câu PostgreSQL SELECT chỉ đọc cho câu hỏi mà các công cụ khác không trả lời được (ví dụ theo thứ trong tuần, "
    "giờ, phiên bản ứng dụng, nguồn, ngôn ngữ, đánh giá lệch pha). " + SCHEMA_DOC,
    {"sql": {"type": "string", "description": "Một câu SELECT hoặc WITH, không chú thích, không chấm phẩy"}},
    ["sql"])
SQL_RULE = ("\n- Ưu tiên các công cụ có sẵn; chỉ dùng query_warehouse khi chúng không trả lời được. "
            "Đặt tên cột kết quả dễ hiểu; tỷ lệ thì tính sẵn thành phần trăm, làm tròn 1 chữ số.")
SQL_ROWS_TO_LLM = 40


@dataclass
class AgentResult:
    answer: str
    mode: str                      # agent_llm hoặc truy_van_tham_so
    model: str | None = None
    tools_used: list[str] = field(default_factory=list)
    data: list[dict[str, Any]] = field(default_factory=list)
    fallback_reason: str | None = None
    tier1: ChatResult | None = None
    sql: str | None = None         # câu SQL do LLM viết đã chạy thành công (I1), hiện cho người dùng kiểm
    chart: dict[str, Any] | None = None


def _parse_month(value: Any) -> date | None:
    if not value:
        return None
    m = re.fullmatch(r"\s*(\d{4})-(\d{1,2})\s*", str(value))
    if not m or not 1 <= int(m.group(2)) <= 12:
        return None
    return date(int(m.group(1)), int(m.group(2)), 1)


def _round(value: Any) -> Any:
    if isinstance(value, float):
        return round(value, 3)
    if isinstance(value, date):
        return value.isoformat()
    return value


def _clean_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for row in rows:
        item = {k: _round(v) for k, v in row.items()}
        for key in ("negative_rate",):
            if isinstance(row.get(key), (int, float)):
                item[f"{key}_pct"] = round(float(row[key]) * 100, 1)
        if isinstance(row.get("new_review_count"), int):
            item["it_mau"] = row["new_review_count"] < MIN_SAMPLE
        out.append(item)
    return out


class ToolBox:
    """Thực thi công cụ bằng các truy vấn có tham số của Store. Tham số lạ bị bỏ qua hoặc báo lỗi rõ ràng."""

    def __init__(self, store: Store, latest_complete: date, latest_data: date, allow_current: bool = False) -> None:
        self.store = store
        self.latest_complete = latest_complete
        self.latest_data = latest_data
        self.allow_current = allow_current  # người dùng hỏi rõ tháng đang diễn ra
        self.names = store.platform_names()
        self.sql: str | None = None
        self._moved: str | None = None       # tháng chưa kết thúc đã đổi sang tháng trọn trong lượt gọi hiện tại

    def _complete(self, month: date | None) -> date | None:
        """LLM hay tự điền tháng đang diễn ra (số liệu thiếu): đổi sang tháng trọn gần nhất nếu người dùng không hỏi rõ."""
        if month and month > self.latest_complete and not self.allow_current:
            self._moved = f"{month:%m/%Y}"
            return self.latest_complete
        return month

    def t_query_warehouse(self, args: dict[str, Any]) -> dict[str, Any]:
        sql = validate_sql(str(args.get("sql") or ""))
        try:
            rows = run_readonly(self.store.conn, sql)
        except psycopg.Error as exc:
            # Chỉ trả dòng đầu của lỗi để LLM sửa câu; không lộ chi tiết kết nối.
            return {"loi": f"Câu SQL lỗi khi chạy: {str(exc).splitlines()[0][:200]}"}
        self.sql = sql
        out: dict[str, Any] = {"so_dong": len(rows), "ket_qua": rows[:SQL_ROWS_TO_LLM]}
        if len(rows) > SQL_ROWS_TO_LLM:
            out["ghi_chu"] = f"Chỉ đưa {SQL_ROWS_TO_LLM} dòng đầu; kết quả giới hạn {ROW_LIMIT} dòng."
        return out

    def _platform(self, value: Any) -> str | None:
        if not value:
            return None
        key = fold(str(value)).replace(" ", "")
        for name in self.names:
            if fold(name).replace(" ", "") == key:
                return name
        raise ValueError(f"Không có nền tảng '{value}'. Danh sách: {', '.join(self.names)}")

    def _period(self, args: dict[str, Any], default_months: int = 1) -> Period:
        start, end = self._complete(_parse_month(args.get("start_month"))), self._complete(_parse_month(args.get("end_month")))
        if not end:
            end = self.latest_complete
        if not start:
            start = _add_months(end, -(default_months - 1))
        if start > end:
            start, end = end, start
        label = f"{start:%m/%Y}" if start == end else f"{start:%m/%Y} đến {end:%m/%Y}"
        return Period(start, end, label)

    def run(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        handler: Callable[[dict[str, Any]], dict[str, Any]] | None = getattr(self, f"t_{name}", None)
        if handler is None:
            return {"loi": f"Không có công cụ {name}"}
        self._moved = None
        try:
            out = handler(args)
        except ValueError as exc:
            return {"loi": str(exc)}
        if self._moved and isinstance(out, dict):
            out["ghi_chu_ky"] = (f"Tháng {self._moved} chưa kết thúc nên đã dùng tháng trọn gần nhất "
                                 f"{self.latest_complete:%m/%Y}.")
        return out

    def t_aspect_sentiment(self, args: dict[str, Any]) -> dict[str, Any]:
        platform = self._platform(args.get("platform"))
        period = self._period(args, default_months=12)
        rows = self.store.aspects(platform, period)
        for row in rows:
            row["ty_le_tieu_cuc_pct"] = round(100.0 * row["luot_tieu_cuc"] / row["luot_nhac"], 1) if row["luot_nhac"] else None
        return {"nen_tang": platform or "tất cả", "ky": period.label, "ket_qua": rows,
                "han_che": "Đầu ra mô hình M2: Technical và Customer Service bị đẩy cao tỷ lệ tiêu cực; chỉ Academic đủ tin cậy để so sánh."}

    def t_data_coverage(self, _args: dict[str, Any]) -> dict[str, Any]:
        totals = self.store.totals()
        groups = {r["platform_name"]: r["platform_group"] for r in self.store.aggregate(
            Period(date(2000, 1, 1), self.latest_data, ""))}
        return {"tong_danh_gia": totals["reviews"], "ngay_dau": _round(totals["first"]), "ngay_cuoi": _round(totals["last"]),
                "thang_da_ket_thuc_gan_nhat": f"{self.latest_complete:%Y-%m}",
                "nen_tang": [{"ten": n, "nhom": groups.get(n)} for n in self.names]}

    def t_platform_metrics(self, args: dict[str, Any]) -> dict[str, Any]:
        platforms = [self._platform(p) for p in (args.get("platforms") or [])][:9]
        period = self._period(args)
        rows = self.store.aggregate(period, [p for p in platforms if p])
        return {"ky": period.label, "ket_qua": _clean_rows(rows)}

    def t_rank_platforms(self, args: dict[str, Any]) -> dict[str, Any]:
        metric = args.get("metric") if args.get("metric") in METRICS else "sentiment_index"
        group = args.get("group") if args.get("group") in GROUPS else None
        period = self._period(args)
        rows = self.store.aggregate(period, grp=group)
        enough = [r for r in rows if r["new_review_count"] >= MIN_SAMPLE and r.get(metric) is not None]
        ranked = sorted(enough, key=lambda r: r[metric], reverse=not bool(args.get("ascending")))
        few = sorted(r["platform_name"] for r in rows if 0 < r["new_review_count"] < MIN_SAMPLE)
        return {"ky": period.label, "chi_so": metric, "xep_hang": _clean_rows(ranked),
                "khong_xep_hang_vi_it_mau": few}

    def t_monthly_trend(self, args: dict[str, Any]) -> dict[str, Any]:
        platform = self._platform(args.get("platform"))
        if not platform:
            raise ValueError("Cần tên nền tảng")
        months = max(1, min(int(args.get("months") or 6), 36))
        until = self._complete(_parse_month(args.get("until_month"))) or self.latest_complete
        return {"nen_tang": platform, "theo_thang": _clean_rows(self.store.monthly(platform, months, until))}

    def t_compare_groups(self, args: dict[str, Any]) -> dict[str, Any]:
        period = self._period(args, default_months=12)
        out = []
        for grp in GROUPS:
            rows = self.store.aggregate(period, grp=grp)
            n = sum(r["new_review_count"] for r in rows)
            if not n:
                continue
            si = sum((r["sentiment_index"] or 0) * r["new_review_count"] for r in rows) / n
            neg = sum((r["negative_rate"] or 0) * r["new_review_count"] for r in rows) / n
            out.append({"nhom": grp, "so_nen_tang": len(rows), "new_review_count": n, "sentiment_index": si,
                        "negative_rate": neg})
        return {"ky": period.label, "ket_qua": _clean_rows(out)}

    def t_forecast(self, args: dict[str, Any]) -> dict[str, Any]:
        platform = self._platform(args.get("platform"))
        if not platform:
            raise ValueError("Cần tên nền tảng")
        rows = [r for r in self.store.forecast(platform) if r["actual_value"] is None]
        return {"nen_tang": platform, "du_bao": _clean_rows(rows),
                "ghi_chu": "Kiểm định E4: M3 chưa tốt hơn mốc trung bình trượt 3 tháng, chỉ dùng tham khảo."}

    def t_open_alerts(self, args: dict[str, Any]) -> dict[str, Any]:
        platform = self._platform(args.get("platform"))
        return {"so_canh_bao_dang_mo": self.store.alert_count(platform),
                "gan_nhat": _clean_rows(self.store.alerts(platform))}

    def t_events(self, args: dict[str, Any]) -> dict[str, Any]:
        platform = self._platform(args.get("platform"))
        kind = args.get("event_type") if args.get("event_type") in ("cap_nhat", "khuyen_mai", "mua_thi", "su_co") else None
        period = self._period(args) if args.get("start_month") or args.get("end_month") else None
        return {"su_kien": _clean_rows(self.store.events(platform, period, kind))}

    def t_news_sentiment(self, args: dict[str, Any]) -> dict[str, Any]:
        platform = self._platform(args.get("platform"))
        group = args.get("group") if args.get("group") in GROUPS else None
        return {"bao_chi": _clean_rows(self.store.news(platform, group))}

    def t_negative_topics(self, _args: dict[str, Any]) -> dict[str, Any]:
        rows = self.store.topics_m4()
        if not rows:
            return {"loi": "Kho chưa có kết quả M4 (chưa chạy migration 0013 hoặc run_m4.py)."}
        total = sum(r["review_count"] for r in rows)
        samples = self.store.topic_samples()
        return {
            "tong_danh_gia_duoc_gom": total,
            "so_chu_de": len(rows),
            "silhouette": round(float(rows[0]["silhouette_score"]), 3),
            "chu_de": [{"ten": r["topic_name"] or f"Cụm {r['cluster_id']}", "so_danh_gia": r["review_count"],
                        "ty_le_pct": round(100.0 * r["review_count"] / total, 1),
                        "tu_khoa": [str(k).replace("_", " ") for k in (r["keywords"] or [])[:6]],
                        "danh_gia_mau": pick_quotes(samples, r["cluster_id"], limit=2)} for r in rows],
            "han_che": "Silhouette thấp nên chủ đề chỉ mang tính gợi ý; cụm 'Tiêu cực chung' gom các câu ngắn, chung chung; "
                       "kết quả chung cho 9 nền tảng, không tách theo nền tảng.",
        }

    def t_explain_metric(self, args: dict[str, Any]) -> dict[str, Any]:
        key = EXPLAIN_TOPICS.get(str(args.get("topic")), "")
        for keys, text in EXPLAIN:
            if key in [k.strip() for k in keys]:
                return {"giai_thich": text}
        return {"loi": "Chủ đề không có"}


# ------------------------------------------------------------------------------------------- kiểm tra số liệu
# Số trong văn bản: 1.253 / 1 253 (hàng nghìn), 38,9 (kiểu Việt), 38.9 (kiểu Anh), -8,9 / −8,9
_NUMBER = re.compile(r"(?<![\w/.,])[-−]?\d{1,3}(?:[.\u00a0\u202f ]\d{3})+(?:,\d+)?(?![\w/])"
                     r"|(?<![\w/.,])[-−]?\d+(?:[.,]\d+)?(?![\w/])")


def _candidates(token: str) -> set[float]:
    """Các cách hiểu hợp lý của một số viết tay: 1,253 có thể là 1,253 (Việt) hoặc 1253 (Anh)."""
    t = token.replace("−", "-").replace("\u00a0", " ").replace("\u202f", " ")
    out: set[float] = set()
    if " " in t or re.search(r"\.\d{3}(?!\d)", t) and t.count(".") >= 1 and "," not in t.split(".")[-1]:
        try:
            out.add(float(t.replace(" ", "").replace(".", "").replace(",", ".")))
        except ValueError:
            pass
    for cand in (t.replace(" ", "").replace(",", "."), t.replace(" ", "").replace(",", "")):
        try:
            out.add(float(cand))
        except ValueError:
            pass
    return out


def _to_float(token: str) -> float:
    vals = _candidates(token)
    if not vals:
        raise ValueError(token)
    return sorted(vals)[0]


def _collect_numbers(value: Any, bag: list[float]) -> None:
    if isinstance(value, bool):
        return
    if isinstance(value, (int, float)):
        bag.append(float(value))
    elif isinstance(value, dict):
        for v in value.values():
            _collect_numbers(v, bag)
    elif isinstance(value, list):
        for v in value:
            _collect_numbers(v, bag)
    elif isinstance(value, str):
        for token in _NUMBER.findall(value):
            try:
                bag.append(_to_float(token))
            except ValueError:
                pass


def chart_from_tool(name: str, out: Any) -> dict[str, Any] | None:
    """Biểu đồ từ kết quả một công cụ (None nếu công cụ đó không hợp vẽ hoặc bị lỗi)."""
    if not isinstance(out, dict) or "loi" in out:
        return None
    if name == "rank_platforms" and out.get("xep_hang"):
        metric = out.get("chi_so") or "sentiment_index"
        points, unit = metric_points(out["xep_hang"], "platform_name", metric)
        return make_chart("bar", f"{METRIC_LABEL.get(metric, metric).capitalize()} · {out.get('ky', '')}", points, unit)
    if name == "monthly_trend" and out.get("theo_thang"):
        return make_chart("line", f"Sentiment Index theo tháng · {out.get('nen_tang', '')}",
                          [(_month_label(r.get("month_start")), r.get("sentiment_index")) for r in out["theo_thang"]])
    if name == "platform_metrics" and len(out.get("ket_qua") or []) >= 2:
        return make_chart("bar", f"Sentiment Index · {out.get('ky', '')}",
                          metric_points(out["ket_qua"], "platform_name", "sentiment_index")[0])
    if name == "compare_groups" and out.get("ket_qua"):
        points = [(GROUPS.get(r["nhom"], r["nhom"]), r.get("sentiment_index")) for r in out["ket_qua"]]
        return make_chart("bar", f"Sentiment Index theo nhóm · {out.get('ky', '')}", points)
    if name == "negative_topics" and out.get("chu_de"):
        return make_chart("bar", "Số đánh giá tiêu cực theo chủ đề (M4)",
                          [(c["ten"], c["so_danh_gia"]) for c in out["chu_de"]])
    return None


def chart_from_tools(names: list[str], outputs: list[Any]) -> dict[str, Any] | None:
    """Biểu đồ của công cụ gọi sau cùng có thể vẽ (công cụ sau thường là câu trả lời chính)."""
    for name, out in reversed(list(zip(names, outputs))):
        chart = chart_from_tool(name, out)
        if chart:
            return chart
    return None


def _month_label(value: Any) -> str:
    text = str(value or "")
    m = re.match(r"(\d{4})-(\d{2})", text)
    return f"{m.group(2)}/{m.group(1)}" if m else text


def verify_numbers(answer: str, tool_outputs: list[Any]) -> list[str]:
    """Trả các số trong câu trả lời KHÔNG truy được về kết quả công cụ (rỗng nghĩa là đạt).

    Chấp nhận: số có trong kết quả (làm tròn 0 đến 2 chữ số, hoặc ×100 cho tỷ lệ), hiệu hai số trong kết quả
    (ví dụ "tăng 5,2 điểm"), số nguyên nhỏ đến 36 (thứ hạng, số tháng), năm 2000 đến 2100, phần của ngày tháng.
    """
    known: list[float] = []
    for output in tool_outputs:
        _collect_numbers(output, known)
    variants = set()
    for x in known:
        # Giá trị tuyệt đối: LLM hay viết dấu âm bằng gạch ngang "–" (không nhận ra là số âm) hoặc nói "giảm 8,9".
        for v in (x, x * 100, abs(x), abs(x) * 100):
            for d in (0, 1, 2, 3):
                variants.add(round(v, d))
    diffs = set()
    sample = known[:200]
    for i, a in enumerate(sample):
        for b in sample[i + 1:]:
            for d in (0, 1, 2):
                diffs.add(round(abs(a - b), d))
    unknown = []
    text = re.sub(r"\b\d{1,2}/\d{1,2}/\d{4}\b|\b\d{1,2}/\d{4}\b|\b\d{4}-\d{2}(?:-\d{2})?\b", " ", answer)
    for token in _NUMBER.findall(text):
        cands = _candidates(token)
        if not cands:
            continue
        ok = False
        for value in cands:
            if value.is_integer() and (0 <= value <= 36 or value in (-100, 100) or 2000 <= value <= 2100):
                ok = True
                break
            frac = re.search(r"[.,](\d+)$", token)
            # Phần sau dấu có 3 chữ số là mơ hồ (1.253 hàng nghìn, hoặc 0,663 thập phân) nên thử cả hai cách làm tròn.
            digits_options = {min(len(frac.group(1)), 3), 0} if frac else {0}
            if any(round(abs(value), d) in variants or round(abs(value), d) in diffs for d in digits_options):
                ok = True
                break
        if not ok:
            unknown.append(token)
    return unknown


_FIELD = r"[a-z]+(?:_[a-z0-9]+)+"
# Ngoặc chỉ chứa tên trường kỹ thuật, ví dụ "(negative_rate_pct)" hoặc "(19,8 % = negative_rate_pct)".
_FIELD_PAREN = re.compile(r"\s*\((?:[^()]*?=\s*)?`?" + _FIELD + r"`?\)")
_FIELD_BARE = re.compile(r"`" + _FIELD + r"`")


def strip_field_names(text: str) -> str:
    """Bỏ tên trường dữ liệu kỹ thuật mà LLM đôi khi chép vào câu trả lời (lời nhắc đã cấm nhưng không luôn được tuân)."""
    text = _FIELD_PAREN.sub("", text)
    return _FIELD_BARE.sub("", text)


# ------------------------------------------------------------------------------------------- vòng agent
class ChatAgent:
    def __init__(self, store: Store, chain: LLMChain, today: date | None = None,
                 time_budget: float = TIME_BUDGET_SECONDS, allow_sql: bool = False) -> None:
        self.allow_sql = allow_sql
        self.store = store
        self.chain = chain
        self.today = today or date.today()
        self.time_budget = time_budget

    def _tier1(self, question: str, reason: str | None) -> AgentResult:
        result = Responder(self.store, today=self.today).answer(question)
        return AgentResult(answer=result.answer, mode="truy_van_tham_so", data=result.data,
                           fallback_reason=reason, tier1=result, chart=result.chart)

    def answer(self, question: str) -> AgentResult:
        if not self.chain.configured:
            return self._tier1(question, "chưa cấu hình khóa LLM")
        latest_complete, latest_data = self.store.month_bounds(self.today)
        folded = fold(question)
        asked, _ = parse_period(folded, latest_complete, latest_data)
        allow_current = has(folded, CURRENT_MONTH_KW) or bool(asked and asked.end > latest_complete)
        toolbox = ToolBox(self.store, latest_complete, latest_data, allow_current=allow_current)
        current_rule = ""
        if has(folded, CURRENT_MONTH_KW) and latest_data > latest_complete:
            current_rule = (f"\nCâu hỏi này hỏi tháng đang diễn ra: dùng start_month và end_month = {latest_data:%Y-%m}, "
                            f"và nói rõ tháng {latest_data:%m/%Y} chưa kết thúc nên số liệu còn thiếu.")
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT.format(
                today=f"{self.today:%d/%m/%Y}", latest_complete=f"{latest_complete:%m/%Y}",
                latest_data=f"{latest_data:%m/%Y}", min_sample=MIN_SAMPLE)
                + (SQL_RULE if self.allow_sql else "") + current_rule},
            {"role": "user", "content": question},
        ]
        tools_used: list[str] = []
        outputs: list[Any] = []
        model = None
        deadline = self.chain.clock() + self.time_budget
        try:
            for step in range(MAX_TOOL_STEPS + 1):
                allow_tools = step < MAX_TOOL_STEPS
                tools = [*TOOLS, SQL_TOOL] if self.allow_sql else TOOLS
                message, model = self.chain.chat(messages, tools if allow_tools else None, deadline=deadline)
                calls = message.get("tool_calls") or []
                if not calls or not allow_tools:
                    content = strip_field_names((message.get("content") or "").strip())
                    if not content:
                        return self._tier1(question, "LLM không trả lời nội dung")
                    unknown = verify_numbers(content, outputs)
                    if unknown:
                        return self._tier1(question, f"câu trả lời LLM có số không có nguồn: {', '.join(unknown[:5])}")
                    return AgentResult(answer=content, mode="agent_llm", model=model, tools_used=tools_used,
                                       data=[o for o in outputs if isinstance(o, dict)], sql=toolbox.sql,
                                       chart=chart_from_tools(tools_used, outputs))
                messages.append({"role": "assistant", "content": message.get("content") or "", "tool_calls": calls})
                for call in calls[:4]:
                    fn = call.get("function") or {}
                    name = fn.get("name", "")
                    try:
                        args = json.loads(fn.get("arguments") or "{}")
                    except json.JSONDecodeError:
                        args = {}
                    if name == SQL_TOOL["function"]["name"] and not self.allow_sql:
                        output = {"loi": "Công cụ này đang tắt"}
                    else:
                        output = toolbox.run(name, args if isinstance(args, dict) else {})
                    tools_used.append(name)
                    outputs.append(output)
                    messages.append({"role": "tool", "tool_call_id": call.get("id", name), "name": name,
                                     "content": json.dumps(output, ensure_ascii=False, default=str)})
        except LLMUnavailable as exc:
            return self._tier1(question, f"LLM không khả dụng ({exc})")
        return self._tier1(question, "vượt số bước công cụ")
