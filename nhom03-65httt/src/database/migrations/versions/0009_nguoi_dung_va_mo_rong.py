"""Tài khoản website, cấu hình nguồn, view lọc ngôn ngữ/phiên bản, vai trò chỉ đọc chatbot_ro

Chạy tệp schema/09_schema_nguoi_dung_va_mo_rong.sql (mẫu: 0008_wiki_pageviews.py). Cần migration 0008 đã áp dụng.

Revision ID: 0009
Revises: 0008
Create Date: 2026-11-29
"""
from typing import Sequence, Union

from alembic import op

from migrations.sql_helpers import run_sql_file

revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    run_sql_file("09_schema_nguoi_dung_va_mo_rong.sql")


def downgrade() -> None:
    # CHỈ DÙNG CHO MÁY PHÁT TRIỂN: xóa những gì tệp 09 tạo (mất tài khoản đã đăng ký).
    op.execute("DROP VIEW IF EXISTS dw.v_aspect_month")
    op.execute("DROP VIEW IF EXISTS dw.v_review_filter")
    op.execute("DROP INDEX IF EXISTS raw.ix_review_raw_source_review")
    op.execute("DROP SCHEMA IF EXISTS app CASCADE")
    op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA dw FROM chatbot_ro")
    op.execute("ALTER DEFAULT PRIVILEGES IN SCHEMA dw REVOKE SELECT ON TABLES FROM chatbot_ro")
    op.execute("REVOKE USAGE ON SCHEMA dw FROM chatbot_ro")
    op.execute("DROP ROLE IF EXISTS chatbot_ro")
