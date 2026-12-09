"""Ghi nhan nguoi xu ly, thoi diem xu ly va ghi chu ket qua cho canh bao.

Revision ID: 0014
Revises: 0013
"""
from typing import Sequence, Union

from alembic import op

from migrations.sql_helpers import run_sql_file

revision: str = "0014"
down_revision: Union[str, None] = "0013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    run_sql_file("14_xu_ly_canh_bao.sql")


def downgrade() -> None:
    op.execute("ALTER TABLE dw.fact_alert DROP CONSTRAINT IF EXISTS fact_alert_resolution_note_len")
    op.execute("ALTER TABLE dw.fact_alert DROP COLUMN IF EXISTS resolution_note")
    op.execute("ALTER TABLE dw.fact_alert DROP COLUMN IF EXISTS handled_at")
    op.execute("ALTER TABLE dw.fact_alert DROP COLUMN IF EXISTS handled_by")
