"""Phản hồi cho nhãn AI (X2) và bảng yếu tố tác động lên SI, BHI (I5)

Chạy tệp schema/11_schema_phan_hoi_tac_dong.sql. Cần migration 0010 đã áp dụng.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-04
"""
from typing import Sequence, Union

from alembic import op

from migrations.sql_helpers import run_sql_file

revision: str = "0011"
down_revision: Union[str, None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    run_sql_file("11_schema_phan_hoi_tac_dong.sql")


def downgrade() -> None:
    # CHỈ DÙNG CHO MÁY PHÁT TRIỂN: mất mọi phản hồi người dùng đã bấm.
    op.execute("DROP TABLE IF EXISTS dw.fact_driver_impact")
    op.execute("DROP TABLE IF EXISTS app.review_feedback")
