"""Kiểm thử phương án nhập CSV/Excel dự phòng (src/etl/import_manual.py). Không cần cơ sở dữ liệu."""

from __future__ import annotations

import csv
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import import_manual as im  # noqa: E402
from load.load_raw import REQUIRED_COLUMNS, read_csv_rows  # noqa: E402

PLATFORMS = ["ELSA Speak", "Duolingo"]
CRAWLED = "2026-12-01T00:00:00+00:00"


def test_nhan_ten_cot_tieng_viet_co_dau():
    mapping = im.map_columns(["Nền tảng", "Nội dung", "Số sao", "Ngày", "Người dùng", "Phiên bản"])
    assert mapping == {
        "product": "Nền tảng", "text": "Nội dung", "rating": "Số sao",
        "created_at": "Ngày", "author": "Người dùng", "app_version": "Phiên bản",
    }


def test_chuan_hoa_dong_hop_le_va_khong_luu_ten_that():
    rows = [{"nen_tang": "elsa speak", "noi_dung": "Ứng dụng rất hữu ích", "so_sao": "5",
             "ngay": "30/11/2026", "nguoi_dung": "Nguyễn Văn A"}]
    good, errors = im.convert_rows(rows, "khao_sat", None, PLATFORMS, CRAWLED)
    assert errors == []
    row = good[0]
    assert list(row) == list(REQUIRED_COLUMNS)
    assert row["product"] == "ELSA Speak"  # đưa về đúng tên trong platforms.yml
    assert row["rating"] == "5"
    assert row["created_at"] == "2026-11-30T00:00:00+07:00"
    assert row["lang_guess"] == "vi"
    assert row["author_hash"] and "Nguyễn" not in row["author_hash"]
    assert row["review_id"].startswith("manual-")


def test_ma_danh_gia_on_dinh_khi_nhap_lai():
    rows = [{"noi_dung": "Bài học hay", "ngay": "2026-11-30"}]
    first, _ = im.convert_rows(rows, "nhap_tay", "Duolingo", PLATFORMS, CRAWLED)
    second, _ = im.convert_rows(rows, "nhap_tay", "Duolingo", PLATFORMS, "2026-12-02T00:00:00+00:00")
    assert first[0]["review_id"] == second[0]["review_id"]


@pytest.mark.parametrize("row, loi", [
    ({"nen_tang": "Duolingo", "noi_dung": ""}, "thiếu nội dung"),
    ({"nen_tang": "Ứng dụng lạ", "noi_dung": "tốt"}, "không có trong config/platforms.yml"),
    ({"nen_tang": "Duolingo", "noi_dung": "tốt", "so_sao": "7"}, "không thuộc 1 đến 5"),
    ({"nen_tang": "Duolingo", "noi_dung": "tốt", "ngay": "hôm qua"}, "không đọc được"),
])
def test_bo_dong_loi_va_bao_ly_do(row, loi):
    good, errors = im.convert_rows([row], "nhap_tay", None, PLATFORMS, CRAWLED)
    assert good == []
    assert loi in errors[0]


def test_thieu_cot_noi_dung_hoac_nen_tang():
    _, errors = im.convert_rows([{"so_sao": "5"}], "nhap_tay", "Duolingo", PLATFORMS, CRAWLED)
    assert "cột nội dung" in errors[0]
    _, errors = im.convert_rows([{"noi_dung": "tốt"}], "nhap_tay", None, PLATFORMS, CRAWLED)
    assert "--platform" in errors[0]


def test_tep_ghi_ra_doc_duoc_bang_bo_nap_raw(tmp_path):
    good, _ = im.convert_rows([{"noi_dung": "Rất tốt", "so_sao": 4.0}], "nhap_tay", "Duolingo", PLATFORMS, CRAWLED)
    target = tmp_path / "nhap_tay_mau.csv"
    im.write_standard_csv(good, target)
    loaded = read_csv_rows(target)  # cùng hàm ETL dùng ở bước raw
    assert len(loaded) == 1
    assert loaded[0][0] == "nhap_tay" and loaded[0][1] == "Duolingo" and loaded[0][4] == 4


def test_doc_excel_va_o_ngay_kieu_datetime(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.append(["Nền tảng", "Nội dung", "Số sao", "Ngày"])
    sheet.append(["Duolingo", "Học vui", 5, datetime(2026, 11, 30, 8, 0)])
    sheet.append([None, None, None, None])  # dòng trống bị bỏ qua
    path = tmp_path / "mau.xlsx"
    book.save(path)

    rows = im.read_table(path)
    good, errors = im.convert_rows(rows, "nhap_tay", None, PLATFORMS, CRAWLED)
    assert errors == [] and len(good) == 1
    assert good[0]["rating"] == "5"
    assert good[0]["created_at"] == "2026-11-30T08:00:00+07:00"


def test_tep_mau_tao_ra_hop_le(tmp_path):
    sample = tmp_path / "mau.csv"
    assert im.main(["--tao-mau", str(sample)]) == 0
    with sample.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    platforms = [p["id"] for p in im.load_platforms()]  # danh sách thật trong config/platforms.yml
    good, errors = im.convert_rows(rows, "mau", None, platforms, CRAWLED)
    assert errors == [] and len(good) == len(rows) == 3


def test_main_dry_run_khong_ghi_tep(tmp_path, capsys):
    src = tmp_path / "vao.csv"
    src.write_text("nen_tang,noi_dung\nDuolingo,Hay\n", encoding="utf-8")
    out = tmp_path / "ra"
    assert im.main([str(src), "--dry-run", "--out", str(out)]) == 0
    assert not out.exists()
    assert "hợp lệ 1" in capsys.readouterr().out
