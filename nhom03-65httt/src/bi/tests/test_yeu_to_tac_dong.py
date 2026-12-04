"""Kiểm thử I5 bằng dữ liệu giả: hệ số đúng dấu, khoảng tin cậy chứa giá trị thật, khác biệt cố định giữa nền tảng bị loại."""

import sys
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src" / "bi" / "analysis"))

from yeu_to_tac_dong import ASPECTS, build_panel, estimate, within  # noqa: E402


def test_estimate_recovers_effects_despite_platform_offsets():
    rng = np.random.default_rng(7)
    groups = ["A"] * 60 + ["B"] * 60
    x = rng.uniform(0, 30, size=(120, 4))
    x[60:] += 20                                          # nền tảng B vừa bị chê nhiều hơn
    true = np.array([-1.5, -0.5, 0.0, -2.0])
    offset = np.where(np.array(groups) == "B", 80.0, 0.0)  # vừa có mức nền cao hơn: nếu gộp thô sẽ đảo dấu
    y = x @ true + offset + rng.normal(0, 2, size=120)

    result = estimate(groups, x, y, samples=300, seed=1)

    for j, item in enumerate(result):
        assert abs(item["effect"] - true[j]) < 0.1
        assert item["ci_low"] <= true[j] <= item["ci_high"]
    assert result[0]["ci_high"] < 0 and result[3]["beta_std"] < 0 and 0.9 < result[0]["r2"] <= 1


def test_same_seed_gives_same_interval():
    rng = np.random.default_rng(3)
    x, y, groups = rng.uniform(0, 10, (50, 4)), rng.normal(0, 1, 50), ["A"] * 50
    assert estimate(groups, x, y, samples=50) == estimate(groups, x, y, samples=50)


def test_within_removes_group_means():
    out = within(["a", "a", "b", "b"], np.array([1.0, 3.0, 10.0, 20.0]))
    assert out.tolist() == [-1.0, 1.0, -5.0, 5.0]


def test_panel_uses_share_of_all_reviews_and_zero_when_not_mentioned():
    rows = [("A", date(2026, 1, 1), 100, 40.0, 60.0, a, 25 if a == "Pricing" else 0) for a in ASPECTS]
    groups, x, y = build_panel(rows)
    assert groups == ["A"] and x.tolist() == [[0.0, 0.0, 0.0, 25.0]] and y["bhi"].tolist() == [60.0]
