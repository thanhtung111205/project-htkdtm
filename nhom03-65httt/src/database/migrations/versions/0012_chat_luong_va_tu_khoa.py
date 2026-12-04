"""Loại kiểm tra chất lượng bổ sung (D25) và bảng từ khóa tiêu cực (D24)

Chạy tệp schema/12_schema_chat_luong_tu_khoa.sql. Cần migration 0011 đã áp dụng.

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-04
"""
from typing import Sequence, Union

from alembic import op

from migrations.sql_helpers import run_sql_file

revision: str = "0012"
down_revision: Union[str, None] = "0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    run_sql_file("12_schema_chat_luong_tu_khoa.sql")


def downgrade() -> None:
    # CHỈ DÙNG CHO MÁY PHÁT TRIỂN: xóa bảng từ khóa; ràng buộc loại kiểm tra giữ nguyên để không mất nhật ký.
    op.execute("DROP TABLE IF EXISTS dw.fact_negative_keyword")
