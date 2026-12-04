"""Bảng khuyến nghị tự sinh dw.fact_recommendation, cấp SELECT cho superset_ro và chatbot_ro

Chạy tệp schema/10_schema_recommendation.sql (mẫu: 0009_nguoi_dung_va_mo_rong.py). Cần migration 0009 đã áp dụng.
Số 0010 thuộc Ngọc Anh (D9); Hưng (I5, X2) ghi vào bảng này, số migration tiếp theo là 0011 (của Hưng).

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-04
"""
from typing import Sequence, Union

from alembic import op

from migrations.sql_helpers import run_sql_file

revision: str = "0010"
down_revision: Union[str, None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    run_sql_file("10_schema_recommendation.sql")


def downgrade() -> None:
    # CHỈ DÙNG CHO MÁY PHÁT TRIỂN: xóa bảng khuyến nghị (mất mọi khuyến nghị đã sinh); quyền đi theo bảng.
    op.execute("DROP TABLE IF EXISTS dw.fact_recommendation")
