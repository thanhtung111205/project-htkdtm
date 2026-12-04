"""Thêm bốn loại kiểm tra chất lượng vào dw.data_quality_log: ty_le_tieng_viet, thieu_truong, nguon_tra_0, phan_bo_sao

Chạy tệp schema/12_schema_quality_checks.sql (mẫu: 0010_fact_recommendation.py). Cần migration 0004 (bảng data_quality_log).
Số 0012 thuộc Ngọc Anh (D25). down_revision là 0010 vì 0011 (của Hưng) chưa có trong nhánh nhom03-65httt lúc viết.
Nếu 0011 cũng nối sau 0010 thì Alembic báo hai đầu (multiple heads): người merge sau đổi down_revision cho khớp thứ tự.

Revision ID: 0012
Revises: 0010
Create Date: 2026-12-04
"""
from typing import Sequence, Union

from alembic import op

from migrations.sql_helpers import run_sql_file

revision: str = "0012"
down_revision: Union[str, None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    run_sql_file("12_schema_quality_checks.sql")


def downgrade() -> None:
    # CHỈ DÙNG CHO MÁY PHÁT TRIỂN: xóa các dòng của bốn loại mới rồi trả ràng buộc về sáu loại như migration 0004.
    op.execute("DELETE FROM dw.data_quality_log WHERE check_type IN "
               "('ty_le_tieng_viet', 'thieu_truong', 'nguon_tra_0', 'phan_bo_sao')")
    op.execute("ALTER TABLE dw.data_quality_log DROP CONSTRAINT IF EXISTS data_quality_log_check_type_check")
    op.execute(
        "ALTER TABLE dw.data_quality_log ADD CONSTRAINT data_quality_log_check_type_check CHECK (check_type IN "
        "('trung_khoa', 'thieu_van_ban', 'sao_ngoai_mien', 'ngay_ngoai_mien', 'mo_coi_khoa_ngoai', 'trung_noi_dung'))"
    )
