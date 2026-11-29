"""Kiểm thử chọn mẫu gán nhãn (HA1): phân tầng, loại tập vàng, tái tạo được. Không cần CSDL."""

import sys
from collections import Counter
from pathlib import Path

import pytest

LABELING_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LABELING_DIR))

import prepare_labeling_data as prep  # noqa: E402

PLATFORMS = ["A", "B", "C"]


def _rows(count_per_platform: int, rating, prefix: str):
    rows = []
    for platform in PLATFORMS:
        for i in range(count_per_platform):
            rows.append({"source": "google_play", "review_id": f"{prefix}-{platform}-{i}", "platform": platform,
                         "rating": rating, "text": f"nội dung riêng số {prefix} {platform} {i} rất dài"})
    return rows


def test_allocate_splits_evenly_and_redistributes_from_small_groups() -> None:
    assert prep.allocate(9, {"a": 100, "b": 100, "c": 100}) == {"a": 3, "b": 3, "c": 3}
    assert prep.allocate(10, {"a": 100, "b": 100, "c": 100}) == {"a": 4, "b": 3, "c": 3}      # dư chia cho nhóm đầu
    # nhóm b chỉ có 1: phần thiếu dồn sang nhóm còn chỗ, tổng vẫn đủ
    result = prep.allocate(9, {"a": 100, "b": 1, "c": 100})
    assert result["b"] == 1 and sum(result.values()) == 9
    # không vượt sức chứa; tổng sức chứa nhỏ hơn mục tiêu thì lấy hết
    assert prep.allocate(50, {"a": 3, "b": 2}) == {"a": 3, "b": 2}
    assert prep.allocate(5, {}) == {}
    assert prep.allocate(5, {"a": 0}) == {"a": 0}


def test_stratum_of_handles_missing_rating() -> None:
    assert prep.stratum_of(None) == "none" and prep.stratum_of("") == "none"
    assert prep.stratum_of(5) == "5" and prep.stratum_of(1) == "1"


def test_prepare_candidates_filters_short_gold_and_duplicate_texts() -> None:
    rows = [
        {"source": "google_play", "review_id": "1", "platform": "A", "rating": 5, "text": "ứng dụng học rất tốt"},
        {"source": "google_play", "review_id": "2", "platform": "A", "rating": 5, "text": "Tốt"},                       # quá ngắn
        {"source": "google_play", "review_id": "3", "platform": "A", "rating": 1, "text": "bài này thuộc tập vàng"},    # trùng khóa vàng
        {"source": "google_play", "review_id": "4", "platform": "B", "rating": 1, "text": "ỨNG DỤNG học RẤT tốt!"},      # trùng văn bản dòng 1
        {"source": "google_play", "review_id": "5", "platform": "B", "rating": 2, "text": "Văn bản trùng tập vàng nè."},  # trùng văn bản vàng
        {"source": "google_play", "review_id": "6", "platform": "B", "rating": 3, "text": "một đánh giá hợp lệ khác"},
    ]
    gold_keys = {("google_play", "3")}
    gold_hashes = {prep.text_hash("văn bản trùng tập vàng nè")}
    kept = prep.prepare_candidates(rows, gold_keys, gold_hashes)
    assert [r["review_id"] for r in kept] == ["1", "6"]


def test_stratified_sample_meets_quotas_balances_platforms_and_is_reproducible() -> None:
    candidates = []
    for rating, prefix in ((1, "x1"), (2, "x2"), (3, "x3"), (None, "yt")):
        candidates += _rows(40, rating, prefix)
    candidates = prep.prepare_candidates(candidates, set(), set())
    strata = {"1": 30, "2": 15, "3": 9, "none": 12}

    sample, shortfall = prep.stratified_sample(candidates, strata, seed=7)
    assert shortfall == {} and len(sample) == sum(strata.values())
    by_stratum = Counter(prep.stratum_of(r["rating"]) for r in sample)
    assert dict(by_stratum) == strata
    one_star = Counter(r["platform"] for r in sample if r["rating"] == 1)
    assert set(one_star.values()) == {10}                          # 30 mẫu chia đều 3 nền tảng
    assert len({r["text_hash"] for r in sample}) == len(sample)    # không trùng văn bản
    assert [r["item_id"] for r in sample[:3]] == ["T00001", "T00002", "T00003"]

    again, _ = prep.stratified_sample(candidates, strata, seed=7)
    assert [(r["item_id"], r["review_id"]) for r in again] == [(r["item_id"], r["review_id"]) for r in sample]
    other, _ = prep.stratified_sample(candidates, strata, seed=8)
    assert [r["review_id"] for r in other] != [r["review_id"] for r in sample]   # đổi hạt thì đổi mẫu


def test_stratified_sample_reports_shortfall_instead_of_inventing_rows() -> None:
    candidates = prep.prepare_candidates(_rows(2, 2, "few"), set(), set())       # chỉ 6 đánh giá 2 sao
    sample, shortfall = prep.stratified_sample(candidates, {"2": 500}, seed=1)
    assert len(sample) == 6
    assert shortfall == {"2": {"muc_tieu": 500, "lay_duoc": 6}}


def test_result_does_not_depend_on_input_order() -> None:
    candidates = prep.prepare_candidates(_rows(20, 5, "ord"), set(), set())
    a, _ = prep.stratified_sample(list(candidates), {"5": 12}, seed=3)
    b, _ = prep.stratified_sample(list(reversed(candidates)), {"5": 12}, seed=3)
    # prepare_candidates sắp xếp cố định, nên đưa vào theo thứ tự nào kết quả cũng như nhau
    c = prep.prepare_candidates(list(reversed(_rows(20, 5, "ord"))), set(), set())
    d, _ = prep.stratified_sample(c, {"5": 12}, seed=3)
    assert [r["review_id"] for r in a] == [r["review_id"] for r in d]
    assert len(b) == 12


def test_read_gold_master_reads_item_source_and_review_id(tmp_path) -> None:
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Khoa_Master"
    sheet.append(["item_id", "product", "source", "rating", "review_id", "created_at", "is_overlap"])
    sheet.append(["R0001", "VUIHOC", "google_play", 2, "abc-1", "2024-03-23", 1])
    sheet.append(["R0002", "ELSA Speak", "app_store_vn", 4, 14732, "2025-10-08", 0])
    sheet.append([None, None, None, None, None, None, None])
    path = tmp_path / "gold.xlsx"
    workbook.save(path)

    gold = prep.read_gold_master(path)
    assert [g["item_id"] for g in gold] == ["R0001", "R0002"]
    assert gold[1]["review_id"] == "14732" and gold[1]["source"] == "app_store_vn"


def test_read_gold_master_rejects_wrong_sheet_or_missing_columns(tmp_path) -> None:
    from openpyxl import Workbook

    workbook = Workbook()
    workbook.active.title = "SheetKhac"
    path = tmp_path / "bad.xlsx"
    workbook.save(path)
    with pytest.raises(ValueError, match="Khoa_Master"):
        prep.read_gold_master(path)

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Khoa_Master"
    sheet.append(["item_id", "product"])
    path2 = tmp_path / "bad2.xlsx"
    workbook.save(path2)
    with pytest.raises(ValueError, match="thiếu cột"):
        prep.read_gold_master(path2)


def test_default_strata_total_four_thousand() -> None:
    assert sum(prep.STRATA.values()) == 4000
