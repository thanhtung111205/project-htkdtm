"""Lượt xem Wikipedia theo tháng clean.wiki_pageviews_monthly, view dw.v_interest_monthly, thêm bước nhật ký bối cảnh

Chạy tệp schema/08_schema_wiki_pageviews.sql (mẫu: 0007_trends_monthly.py). Cần migration 0007 đã áp dụng.

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-30
"""
from typing import Sequence, Union

from alembic import op

from migrations.sql_helpers import run_sql_file

revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    run_sql_file("08_schema_wiki_pageviews.sql")


def downgrade() -> None:
    # CHỈ DÙNG CHO MÁY PHÁT TRIỂN: xóa những gì tệp 08 tạo và trả ràng buộc bước về như 0004.
    op.execute("DROP VIEW IF EXISTS dw.v_interest_monthly")
    op.execute("DROP TABLE IF EXISTS clean.wiki_pageviews_monthly")
    op.execute("DELETE FROM dw.etl_run_log WHERE step IN ('trends', 'wiki', 'app_info')")
    op.execute("ALTER TABLE dw.etl_run_log DROP CONSTRAINT IF EXISTS etl_run_log_step_check")
    op.execute(
        "ALTER TABLE dw.etl_run_log ADD CONSTRAINT etl_run_log_step_check CHECK (step IN "
        "('collect', 'raw', 'clean', 'dw', 'news', 'platform_period', 'score', 'alert'))"
    )
