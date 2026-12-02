"""Kiểm thử đơn vị cho đo độ đồng thuận LLM và nhãn người (D5, dùng dữ liệu giả nhỏ)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import llm_agreement as la  # noqa: E402


def test_majority_gold_resolves_votes_ties_and_skip() -> None:
    annotators = {
        "A": {"1": "tich_cuc", "2": "tieu_cuc", "3": "bo_qua", "4": "trung_tinh", "5": "tich_cuc"},
        "B": {"1": "tich_cuc", "2": "tieu_cuc", "3": "bo_qua", "4": "tieu_cuc", "5": "trung_tinh"},
        "C": {"5": "tich_cuc"},
    }
    gold, stats = la.majority_gold(annotators)
    # 1 -> tich_cuc (2/2), 2 -> tieu_cuc (2/2), 3 -> bo_qua (bỏ), 4 -> hòa (1-1, bỏ), 5 -> tich_cuc (2-1)
    assert gold == {"1": "tich_cuc", "2": "tieu_cuc", "5": "tich_cuc"}
    assert stats == {"items_labeled": 5, "gold_count": 3, "ties_dropped": 1, "skipped_bo_qua": 1}


def test_evaluate_llm_against_human_computes_kappa_f1_and_confusion() -> None:
    human = {"1": "tieu_cuc", "2": "tieu_cuc", "3": "trung_tinh", "4": "tich_cuc", "5": "tich_cuc", "6": "trung_tinh"}
    llm = {"1": "tieu_cuc", "2": "trung_tinh", "3": "trung_tinh", "4": "tich_cuc", "5": "tich_cuc", "6": "bo_qua"}
    res = la.evaluate_llm_against_human(human, llm)
    assert res["n"] == 6
    assert res["agree"] == round(4 / 6, 4)
    assert res["llm_bo_qua"] == 1
    assert 0.4 <= res["kappa"] <= 0.7
    assert len(res["confusion"]) == 3
    assert set(res["f1_per_class"]) == {"tieu_cuc", "trung_tinh", "tich_cuc"}


def test_compare_prompts_picks_higher_kappa_on_shared_subset() -> None:
    human = {"1": "tieu_cuc", "2": "trung_tinh", "3": "tich_cuc", "4": "tieu_cuc", "5": "trung_tinh", "6": "tich_cuc"}
    prompt1 = {"1": "tieu_cuc", "2": "tieu_cuc", "3": "tich_cuc", "4": "tieu_cuc", "5": "tich_cuc", "6": "tich_cuc"}
    prompt2 = {"1": "tieu_cuc", "2": "trung_tinh", "3": "tich_cuc", "4": "tieu_cuc", "5": "trung_tinh", "6": "tich_cuc"}

    comp = la.compare_prompts(human, prompt1, prompt2)
    assert comp["n_shared"] == 6
    assert comp["prompt_2"]["kappa"] == 1.0
    assert comp["prompt_2"]["kappa"] > comp["prompt_1"]["kappa"]
    assert comp["better_prompt"] == "prompt_2"
