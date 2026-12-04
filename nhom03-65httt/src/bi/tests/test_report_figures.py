"""Kiểm thử hàm dựng hình SVG của báo cáo kỹ thuật bằng dữ liệu giả: không cần kết nối kho, không ghi CSDL."""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src" / "bi" / "report"))

import build_report_figures as figs  # noqa: E402

TODAY = date(2026, 12, 4)


def _parse(svg: str) -> ET.Element:
    return ET.fromstring(svg)  # SVG sai cú pháp XML thì ném lỗi


def test_galaxy_svg_is_valid_and_lists_every_table_with_row_count() -> None:
    dims = [("dim_platform", 9), ("dim_time", 6209)]
    facts = [("fact_review", 30209), ("fact_review_sentiment", 30209)]
    edges = [("fact_review", "dim_platform"), ("fact_review", "dim_time"),
             ("fact_review_sentiment", "fact_review"), ("dim_event", "dim_platform")]
    svg = figs.galaxy_svg(dims, facts, edges, TODAY)
    root = _parse(svg)
    assert root.tag.endswith("svg")
    for name, _ in dims + facts:
        assert name in svg
    assert "30.209 dòng" in svg and "6.209 dòng" in svg   # dấu chấm phân cách nghìn
    assert "2 bảng fact, 2 dimension" in svg


def test_galaxy_svg_ignores_edges_to_unknown_tables() -> None:
    svg = figs.galaxy_svg([("dim_a", 1)], [("fact_a", 2)], [("fact_a", "dim_missing")], TODAY)
    _parse(svg)


def test_forecast_svg_marks_forecast_without_actual_and_handles_missing_platform() -> None:
    rows = {"ELSA Speak": [
        (date(2026, 9, 1), 10.0, -20.0, 40.0, 8.0),
        (date(2026, 10, 1), 12.0, -18.0, 42.0, 28.7),
        (date(2026, 12, 1), 27.4, -10.2, 65.0, None),   # dự báo chưa có giá trị thực
    ]}
    svg = figs.forecast_svg(rows, ["ELSA Speak", "Khong Co"], TODAY)
    _parse(svg)
    assert "12/2026: 27.4" in svg
    assert "2 tháng có giá trị thực; dự báo cuối: 12/2026" in svg
    assert "Không có dòng dự báo trong dw.fact_forecast" in svg   # nền tảng thiếu dữ liệu được báo rõ, không vẽ số bịa
