"""Kiểm thử phương án nhập CSV/Excel dự phòng (G10): đọc tệp, tên cột tiếng Việt, kiểm tra dòng lỗi, mã ổn định."""

from __future__ import annotations

import csv
import sys
from datetime import date
from pathlib import Path

import pytest

ETL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ETL_DIR))

import import_manual as im  # noqa: E402

TODAY = date(2026, 11, 29)


def _rows(*items):
    return [dict(zip(("product", "text", "created_at", "rating", "source"), item)) for item in items]


def test_valid_rows_become_collector_format():
    good, bad = im.normalize_rows(_rows(("elsa speak", "Ứng dụng rất hay", "20/11/2026", "5", "")), today=TODAY)
    assert bad == []
    row = good[0]
    assert row["product"] == "ELSA Speak" and row["source"] == "nhap_tay" and row["rating"] == "5"
    assert row["lang_guess"] == "vi"
    assert row["created_at"] == "2026-11-20T05:00:00+00:00"  # 12:00 giờ Việt Nam
    assert row["review_id"].startswith("manual-")
    assert set(row) == set(im.REQUIRED_COLUMNS)


def test_review_id_is_stable_so_reimport_does_not_duplicate():
    a, _ = im.normalize_rows(_rows(("DUOLINGO", "lỗi đăng nhập", "2026-11-18", "", "")), today=TODAY)
    b, _ = im.normalize_rows(_rows(("DUOLINGO", "lỗi đăng nhập", "18/11/2026", "", "")), today=TODAY)
    assert a[0]["review_id"] == b[0]["review_id"]


@pytest.mark.parametrize(
    ("item", "reason"),
    [
        (("Coursera", "hay", "2026-11-01", "", ""), "không có trong config/platforms.yml"),
        (("HOCMAI", "", "2026-11-01", "", ""), "nội dung trống"),
        (("HOCMAI", "hay", "31/02/2026", "", ""), "ngày không đọc được"),
        (("HOCMAI", "hay", "2027-01-01", "", ""), "ngày ở tương lai"),
        (("HOCMAI", "hay", "2026-11-01", "4.5", ""), "số sao"),
        (("HOCMAI", "hay", "2026-11-01", "6", ""), "số sao"),
        (("HOCMAI", "hay", "2026-11-01", "", "facebook"), "nguồn 'facebook' không hợp lệ"),
    ],
)
def test_invalid_rows_are_reported_with_reason(item, reason):
    good, bad = im.normalize_rows(_rows(item), today=TODAY)
    assert good == []
    assert reason in bad[0]["ly_do"] and bad[0]["dong"] == 2


def test_missing_required_column_raises():
    with pytest.raises(im.ImportFileError, match="Thiếu cột bắt buộc"):
        im.normalize_rows([{"product": "HOCMAI", "text": "hay"}], today=TODAY)


def test_read_csv_semicolon_and_vietnamese_headers(tmp_path):
    path = tmp_path / "du_lieu.csv"
    path.write_text("Nền tảng;Nội dung;Ngày;Số sao\nVUIHOC;Thầy cô dạy dễ hiểu;19/11/2026;4\n", encoding="utf-8-sig")
    rows = im.read_table(path)
    good, bad = im.normalize_rows(rows, today=TODAY)
    assert bad == [] and good[0]["product"] == "VUIHOC" and good[0]["rating"] == "4"


def test_read_xlsx_with_date_cells(tmp_path):
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(["nen_tang", "noi_dung", "ngay", "so_sao", "tac_gia"])
    ws.append(["Busuu", "Good app for beginners", date(2026, 11, 10), 5, "Nguyen Van A"])
    ws.append([None, None, None, None, None])  # dòng trống bị bỏ
    path = tmp_path / "du_lieu.xlsx"
    wb.save(path)
    good, bad = im.normalize_rows(im.read_table(path), today=TODAY)
    assert len(good) == 1 and bad == []
    assert good[0]["lang_guess"] == "other"
    assert good[0]["author_hash"] and "Nguyen" not in good[0]["author_hash"]  # chỉ lưu bản băm


def test_sample_template_is_valid():
    rows = im.read_table(ETL_DIR.parents[1] / "docs" / "mau_nhap_du_lieu.csv")
    good, bad = im.normalize_rows(rows, today=TODAY)
    assert len(good) == 3 and bad == []


def test_cli_check_only_writes_normalized_and_error_files(tmp_path):
    path = tmp_path / "tep.csv"
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["nen_tang", "noi_dung", "ngay"])
        w.writerow(["HOCMAI", "hay lắm", "2026-11-01"])
        w.writerow(["Coursera", "hay", "2026-11-01"])
    code = im.main([str(path), "--incoming", str(tmp_path / "incoming")])
    assert code == 0
    assert (tmp_path / "tep_loi.csv").is_file()
    produced = list((tmp_path / "incoming").rglob("*.csv"))
    assert len(produced) == 1 and produced[0].read_text(encoding="utf-8-sig").count("\n") == 2
