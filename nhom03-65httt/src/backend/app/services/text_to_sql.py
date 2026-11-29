"""Chatbot tầng 2: Text-to-SQL CHỈ ĐỌC (đề cương mục 11, tiêu chí chấm g).

Chỉ dùng khi tầng 1 (truy vấn có tham số, chatbot.py) không hiểu câu hỏi và máy chủ có GEMINI_API_KEY.
Bốn lớp bảo vệ, lớp sau không phụ thuộc lớp trước:
  1. Lời nhắc chỉ mô tả các bảng/view của schema dw (không có văn bản đánh giá, tài khoản hay cấu hình).
  2. validate_sql: một câu lệnh SELECT/WITH duy nhất, cấm từ khóa ghi/DDL/hàm hệ thống, chỉ tham chiếu schema dw.
  3. Thực thi trong giao dịch READ ONLY, SET LOCAL ROLE chatbot_ro (chỉ có quyền SELECT trên dw, migration 0008),
     statement_timeout và bọc LIMIT.
  4. Câu trả lời kèm nguyên câu SQL và bảng kết quả để người dùng tự kiểm; tóm tắt chỉ được dùng số có trong kết quả.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
import json
import re
import urllib.error
import urllib.request
from typing import Any, Callable

import psycopg

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"

SCHEMA_DOC = """
Các bảng/view PostgreSQL được phép dùng (chỉ schema dw):
- dw.v_platform_month(platform_name, platform_group ['trong_nuoc'|'quoc_te'], month_start date, new_review_count,
  positive_rate 0-1, negative_rate 0-1, avg_rating 1-5, sentiment_index -100..100, bhi 0-100, review_share_in_group 0-1)
  -> chỉ số theo nền tảng và tháng. Đây là nguồn ưu tiên cho mọi câu hỏi về số đánh giá, cảm xúc, BHI theo thời gian.
- dw.v_review_filter(review_key, full_date, year, month, day_of_week 1-7, is_weekend, hour_key 0-23, platform_name,
  platform_group, category ['hoc_tong_hop'|'ngoai_ngu'], source_name ['google_play'|'app_store_vn'|'youtube'|'nhap_tay'],
  lang ['vi'|'other'], app_version, rating 1-5 hoặc null, thumbs_up, review_length, sentiment_label
  ['tich_cuc'|'trung_tinh'|'tieu_cuc'], is_mismatch (sao cao mà nội dung tiêu cực hoặc ngược lại), quality_flag, is_near_duplicate)
  -> một dòng mỗi đánh giá, KHÔNG có nội dung văn bản.
- dw.v_aspect_month(platform_name, month_start, aspect_name ['Technical'|'Academic'|'Customer Service'|'Pricing'|'Other'],
  mentions, negative_mentions, avg_sentiment_score -1..1) -> khía cạnh từ mô hình M2.
- dw.fact_forecast(platform_key, time_key yyyymmdd, model_key, forecast_value, ci_lower, ci_upper, actual_value)
  nối dw.dim_platform(platform_key, platform_name), dw.dim_time(time_key, full_date), dw.dim_model(model_key, model_name:
  'M3_sentiment_index' hoặc 'M3_negative_rate').
- dw.fact_alert(alert_key, time_key, platform_key, aspect_key, metric_name, metric_value, threshold, detected_at, status
  ['moi'|'dang_xu_ly'|'da_xu_ly'], recommended_action, responsible_department) nối dw.dim_aspect(aspect_key, aspect_name).
- dw.dim_event(event_key, event_type ['cap_nhat'|'khuyen_mai'|'mua_thi'|'su_co'], start_date, end_date, description, platform_key).
- dw.fact_news_sentiment(platform_key, time_key, sentiment_label, sentiment_score) -> cảm xúc tiêu đề báo chí.
Tên nền tảng (platform_name) đúng chính tả: {platforms}.
"""

PROMPT = """Bạn chuyển câu hỏi tiếng Việt thành MỘT câu lệnh PostgreSQL SELECT trên kho dữ liệu EduVision BI.
{schema}
Quy tắc bắt buộc:
- Chỉ một câu SELECT (có thể dùng WITH), không chấm phẩy, không sửa dữ liệu, chỉ dùng các bảng/view ở trên.
- Khi xếp hạng tỷ lệ theo nền tảng, bỏ nền tảng có dưới 30 đánh giá trong kỳ (cỡ mẫu nhỏ).
- Đặt tên cột kết quả bằng tiếng Việt không dấu, dễ hiểu (vd so_danh_gia, ty_le_tieu_cuc).
- Hôm nay là {today}. "Tháng trước" là tháng dương lịch trước tháng hiện tại.
- Nếu câu hỏi không trả lời được bằng các bảng trên (hỏi nội dung đánh giá, thông tin cá nhân, việc ngoài phạm vi)
  thì trả đúng chữ: KHONG_HO_TRO
Chỉ trả về câu SQL trong khối ```sql ... ```, không giải thích.

Câu hỏi: {question}"""

SUMMARY_PROMPT = """Tóm tắt ngắn (tối đa 3 câu, tiếng Việt) để trả lời câu hỏi dựa CHỈ trên kết quả truy vấn dưới đây.
Chỉ dùng con số xuất hiện trong kết quả, không suy diễn thêm số. Nếu kết quả rỗng thì nói không có dữ liệu phù hợp.
Câu hỏi: {question}
Kết quả (JSON, tối đa 20 dòng đầu): {rows}"""

FORBIDDEN = re.compile(
    r"\b(insert|update|delete|merge|drop|alter|create|grant|revoke|truncate|copy|call|do|execute|prepare|deallocate|"
    r"set|reset|lock|vacuum|analyze|cluster|reindex|refresh|comment|security|listen|notify|load|import|into)\b"
    r"|pg_\w+|lo_\w+|dblink|current_setting|set_config|version\s*\(|;",
    re.IGNORECASE,
)
SCHEMA_REF = re.compile(r"\b([a-z_][a-z0-9_]*)\s*\.\s*[a-z_][a-z0-9_]*", re.IGNORECASE)
# Schema khác dw có trong CSDL: tham chiếu tới là từ chối. Bí danh bảng (f.cot) vẫn dùng được.
# Lớp bảo vệ chính vẫn là vai trò chatbot_ro không có quyền ngoài dw; danh sách này chỉ chặn sớm và báo lý do rõ.
BLOCKED_SCHEMAS = {"raw", "clean", "app", "public", "pg_catalog", "information_schema", "pg_toast"}


class UnsafeSql(ValueError):
    pass


class LlmUnavailable(RuntimeError):
    pass


@dataclass
class SqlAnswer:
    answer: str
    sql: str | None = None
    data: list[dict[str, Any]] = field(default_factory=list)
    supported: bool = True


def extract_sql(text: str) -> str | None:
    """Lấy câu SQL trong khối ```sql```; trả None nếu mô hình báo KHONG_HO_TRO."""
    if "KHONG_HO_TRO" in (text or ""):
        return None
    match = re.search(r"```(?:sql)?\s*(.+?)```", text or "", re.DOTALL | re.IGNORECASE)
    sql = (match.group(1) if match else text or "").strip()
    return sql.rstrip().rstrip(";").strip() or None


def _strip_literals_and_comments(sql: str) -> str:
    sql = re.sub(r"--[^\n]*", " ", sql)
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    return re.sub(r"'(?:[^']|'')*'", "''", sql)


def validate_sql(sql: str) -> str:
    """Trả lại câu SQL nếu an toàn, ngược lại ném UnsafeSql kèm lý do."""
    if not sql or len(sql) > 4000:
        raise UnsafeSql("câu lệnh rỗng hoặc quá dài")
    if "/*" in sql or "--" in sql:
        raise UnsafeSql("không cho phép chú thích trong câu lệnh")
    bare = _strip_literals_and_comments(sql)
    if '"' in bare:
        raise UnsafeSql("không cho phép định danh trong dấu ngoặc kép")
    if not re.match(r"^\s*(select|with)\b", bare, re.IGNORECASE):
        raise UnsafeSql("chỉ cho phép SELECT")
    found = FORBIDDEN.search(bare)
    if found:
        raise UnsafeSql(f"từ khóa không được phép: {found.group(0)}")
    for schema in SCHEMA_REF.findall(bare):
        if schema.lower() in BLOCKED_SCHEMAS:
            raise UnsafeSql(f"chỉ được đọc schema dw (gặp {schema})")
    if re.search(r"\b(information_schema|pg_catalog)\b", bare, re.IGNORECASE):
        raise UnsafeSql("không được đọc danh mục hệ thống")
    return sql


def _plain(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def run_readonly(conn: psycopg.Connection, sql: str, timeout_ms: int, row_limit: int) -> list[dict[str, Any]]:
    """Chạy trong giao dịch READ ONLY với vai trò chatbot_ro; luôn hoàn tác."""
    wrapped = f"SELECT * FROM ({sql}) AS ket_qua LIMIT {int(row_limit)}"
    if conn.info.transaction_status != psycopg.pq.TransactionStatus.IDLE:
        conn.rollback()  # kết thúc giao dịch của tầng 1 để SET TRANSACTION READ ONLY áp cho giao dịch mới
    try:
        with conn.transaction():
            with conn.cursor() as cur:
                cur.execute("SET TRANSACTION READ ONLY")
                cur.execute("SET LOCAL ROLE chatbot_ro")
                cur.execute(f"SET LOCAL statement_timeout = {int(timeout_ms)}")
                cur.execute(wrapped)
                columns = [c.name for c in cur.description or []]
                rows = [dict(zip(columns, map(_plain, row))) for row in cur.fetchall()]
                raise _Rollback(rows)
    except _Rollback as done:
        return done.rows


class _Rollback(Exception):
    def __init__(self, rows: list[dict[str, Any]]):
        super().__init__("rollback")
        self.rows = rows


def gemini_generate(api_key: str, models: list[str], prompt: str, timeout: float = 20.0) -> str:
    """Gọi Gemini REST, thử lần lượt các mô hình (mô hình chính rồi dự phòng)."""
    body = json.dumps({
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0, "maxOutputTokens": 1024},
    }).encode("utf-8")
    last = None
    for model in [m for m in models if m]:
        request = urllib.request.Request(GEMINI_URL.format(model=model, key=api_key), data=body, method="POST",
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
            parts = data["candidates"][0]["content"]["parts"]
            return "".join(p.get("text", "") for p in parts)
        except (urllib.error.URLError, TimeoutError, KeyError, IndexError, json.JSONDecodeError) as exc:
            last = exc  # không ghi khóa hay URL vào lỗi
            continue
    raise LlmUnavailable(f"Không gọi được Gemini ({type(last).__name__ if last else 'chưa cấu hình mô hình'})")


Generate = Callable[[str], str]


class TextToSql:
    def __init__(self, conn: psycopg.Connection, generate: Generate, timeout_ms: int = 5000, row_limit: int = 200,
                 today: date | None = None):
        self.conn = conn
        self.generate = generate
        self.timeout_ms = timeout_ms
        self.row_limit = row_limit
        self.today = today or date.today()

    def _platforms(self) -> str:
        with self.conn.cursor() as cur:
            cur.execute("SELECT platform_name FROM dw.dim_platform ORDER BY 1")
            return ", ".join(r[0] for r in cur.fetchall())

    def answer(self, question: str) -> SqlAnswer:
        prompt = PROMPT.format(schema=SCHEMA_DOC.format(platforms=self._platforms()), today=self.today.isoformat(),
                               question=question)
        sql = extract_sql(self.generate(prompt))
        if sql is None:
            return SqlAnswer("Câu hỏi này nằm ngoài phạm vi số liệu của kho (chatbot không đọc nội dung đánh giá hay "
                             "thông tin cá nhân). Hãy hỏi về số đánh giá, cảm xúc, BHI, khía cạnh, dự báo, cảnh báo hoặc sự kiện.",
                             supported=False)
        try:
            validate_sql(sql)
            rows = run_readonly(self.conn, sql, self.timeout_ms, self.row_limit)
        except UnsafeSql as exc:
            return SqlAnswer(f"Tôi không chạy câu truy vấn sinh ra vì lý do an toàn ({exc}). Hãy hỏi cách khác.",
                             sql=sql, supported=False)
        except psycopg.Error as exc:
            return SqlAnswer(f"Câu truy vấn sinh ra bị lỗi khi chạy ({type(exc).__name__}). Hãy hỏi cụ thể hơn, "
                             "ví dụ nêu rõ nền tảng và khoảng thời gian.", sql=sql, supported=False)
        summary = self._summarize(question, rows)
        return SqlAnswer(summary, sql=sql, data=rows)

    def _summarize(self, question: str, rows: list[dict[str, Any]]) -> str:
        if not rows:
            return "Không có dữ liệu phù hợp với câu hỏi trong kho."
        try:
            text = self.generate(SUMMARY_PROMPT.format(question=question,
                                                       rows=json.dumps(rows[:20], ensure_ascii=False)))
            text = text.strip()
        except LlmUnavailable:
            text = ""
        note = f"(Text-to-SQL chỉ đọc, {len(rows)} dòng kết quả; xem câu SQL và bảng bên dưới để kiểm.)"
        return f"{text}\n{note}" if text else f"Kết quả truy vấn có {len(rows)} dòng. {note}"
