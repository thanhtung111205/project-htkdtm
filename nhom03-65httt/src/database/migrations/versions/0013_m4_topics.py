"""Bang ket qua M4 cho chu de danh gia tieu cuc.

Revision ID: 0013
Revises: 0012
"""
from typing import Sequence, Union

from alembic import op

from migrations.sql_helpers import run_sql_file

revision: str = "0013"
down_revision: Union[str, None] = "0012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    run_sql_file("13_m4_topics.sql")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS dw.fact_review_topic_m4")