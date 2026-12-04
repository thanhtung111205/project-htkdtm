"""View tổng hợp từ khóa phổ biến trong đánh giá tiêu cực cho Dashboard 2 (D24).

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
    run_sql_file("10_negative_keywords.sql")


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS dw.v_negative_keyword")
