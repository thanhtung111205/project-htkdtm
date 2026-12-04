"""Text-to-SQL CHỈ ĐỌC cho chatbot tầng 2 (I1, đề cương mục 11): LLM viết một câu SELECT, hệ thống kiểm rồi mới chạy.

Các lớp bảo vệ, lớp sau không phụ thuộc lớp trước:
  1. Mô tả cho LLM chỉ gồm bảng và view của schema dw (không có văn bản đánh giá, tài khoản hay cấu hình).
  2. validate_sql: đúng một câu SELECT hoặc WITH, cấm từ khóa ghi, DDL, hàm hệ thống và schema khác dw.
  3. Chạy trong giao dịch READ ONLY với vai trò chatbot_ro (chỉ SELECT trên dw, migration 0009), hết giờ 5 giây,
     bọc LIMIT 200, luôn hoàn tác.
  4. Câu trả lời kèm nguyên câu SQL để người dùng tự kiểm; số trong câu trả lời vẫn phải truy được về kết quả.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import psycopg

TIMEOUT_MS = 5000
ROW_LIMIT = 200

SCHEMA_DOC = (
    "Chỉ được đọc các đối tượng sau của schema dw. "
    "dw.v_platform_month(platform_name, platform_group 'trong_nuoc'|'quoc_te', month_start date, new_review_count, "
    "positive_rate 0-1, negative_rate 0-1, avg_rating, sentiment_index -100..100, bhi 0-100). "
    "dw.v_review_filter(review_key, full_date, year, month, day_of_week 1-7, is_weekend, hour_key 0-23, platform_name, "
    "platform_group, category, source_name 'google_play'|'app_store_vn'|'youtube'|'nhap_tay', lang 'vi'|'other', "
    "app_version, rating 1-5 hoặc null, thumbs_up, review_length, sentiment_label 'tich_cuc'|'trung_tinh'|'tieu_cuc', "
    "is_mismatch, quality_flag, is_near_duplicate): mỗi đánh giá một dòng, không có nội dung văn bản. "
    "dw.v_aspect_month(platform_name, month_start, aspect_name, mentions, negative_mentions, avg_sentiment_score). "
    "dw.v_interest_monthly(platform_name, month, trends_scaled_to_anchor, wiki_views): mức quan tâm, không phải cảm xúc. "
    "dw.dim_event(event_type, start_date, end_date, description, platform_key) nối dw.dim_platform(platform_key, platform_name). "
    "Xếp hạng tỷ lệ theo nền tảng thì bỏ nền tảng có dưới 30 đánh giá trong kỳ."
)

FORBIDDEN = re.compile(
    r"\b(insert|update|delete|merge|drop|alter|create|grant|revoke|truncate|copy|call|do|execute|prepare|deallocate|"
    r"set|reset|lock|vacuum|analyze|cluster|reindex|refresh|comment|security|listen|notify|load|import|into)\b"
    r"|pg_\w+|lo_\w+|dblink|current_setting|set_config|query_to_xml|version\s*\(|;",
    re.IGNORECASE,
)
SCHEMA_REF = re.compile(r"\b([a-z_][a-z0-9_]*)\s*\.\s*[a-z_][a-z0-9_]*", re.IGNORECASE)
# Schema khác dw: tham chiếu tới là từ chối ngay (bí danh bảng như f.cot vẫn dùng được). Lớp chặn thật là chatbot_ro.
BLOCKED_SCHEMAS = {"raw", "clean", "app", "public", "pg_catalog", "information_schema", "pg_toast"}


class UnsafeSql(ValueError):
    pass


def validate_sql(sql: str) -> str:
    """Trả lại câu SQL (đã bỏ dấu chấm phẩy cuối) nếu an toàn, ngược lại ném UnsafeSql kèm lý do."""
    sql = (sql or "").strip().rstrip(";").strip()
    if not sql or len(sql) > 4000:
        raise UnsafeSql("câu lệnh rỗng hoặc quá dài")
    if "/*" in sql or "--" in sql:
        raise UnsafeSql("không cho phép chú thích trong câu lệnh")
    bare = re.sub(r"'(?:[^']|'')*'", "''", sql)      # bỏ nội dung chuỗi để từ khóa trong chuỗi không bị bắt nhầm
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


class _Rollback(Exception):
    def __init__(self, rows: list[dict[str, Any]]):
        super().__init__("rollback")
        self.rows = rows


def run_readonly(conn: psycopg.Connection, sql: str, timeout_ms: int = TIMEOUT_MS,
                 row_limit: int = ROW_LIMIT) -> list[dict[str, Any]]:
    """Chạy trong giao dịch READ ONLY với vai trò chatbot_ro rồi hoàn tác. Không kiểm câu lệnh: gọi validate_sql trước."""
    wrapped = f"SELECT * FROM ({sql}) AS ket_qua LIMIT {int(row_limit)}"
    if conn.info.transaction_status != psycopg.pq.TransactionStatus.IDLE:
        conn.rollback()
    try:
        with conn.transaction():
            with conn.cursor() as cur:
                cur.execute("SET TRANSACTION READ ONLY")
                cur.execute("SET LOCAL ROLE chatbot_ro")
                cur.execute(f"SET LOCAL statement_timeout = {int(timeout_ms)}")
                # Không truyền tham số: dấu % trong câu của LLM (LIKE 'a%') được giữ nguyên.
                cur.execute(wrapped)
                columns = [c.name for c in cur.description or []]
                raise _Rollback([dict(zip(columns, map(_plain, row))) for row in cur.fetchall()])
    except _Rollback as done:
        return done.rows
