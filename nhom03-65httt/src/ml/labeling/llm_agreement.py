"""Đo độ đồng thuận Cohen's kappa giữa nhãn LLM và nhãn người (D5, đề cương mục 13 & 14 / G28).

Chức năng:
  1. Gộp nhãn nhiều người thành nhãn đa số (`majority_gold`), loại dòng hòa hoặc `bo_qua`.
  2. Tính Cohen's kappa, tỷ lệ đồng ý, ma trận nhầm lẫn và F1 từng lớp giữa LLM và người.
  3. So sánh lời nhắc 1 (`llm_labels_gold.csv`) và lời nhắc 2 (trên tập con 200 dòng) để chọn lời nhắc tốt hơn.

Chạy từ thư mục gốc `nhom03-65httt`:
    python src/ml/labeling/llm_agreement.py --label-dir data/raw/labeling
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
SENTIMENT_DIR = ROOT / "src" / "ml" / "sentiment"
if str(SENTIMENT_DIR) not in sys.path:
    sys.path.insert(0, str(SENTIMENT_DIR))

from sentiment_common import LABEL_DIR, LABEL_TO_ID, LABELS, _read  # noqa: E402

SKIP = "bo_qua"

PROMPT_1_RUBRIC = """Phân loại cảm xúc tổng thể của đánh giá ứng dụng học trực tuyến thành một trong 4 nhãn:
- tich_cuc: khen ngợi, hài lòng, đánh giá tích cực rõ ràng.
- trung_tinh: nhận xét khách quan, khen chê cân bằng, góp ý nhẹ nhàng hoặc hỏi thông tin.
- tieu_cuc: phàn nàn, báo lỗi, bức xúc về giá/chất lượng/hỗ trợ.
- bo_qua: chỉ có emoji, ký tự vô nghĩa hoặc không đủ ngữ cảnh."""

PROMPT_2_STRICT_NEUTRAL = """Bạn là chuyên gia gán nhãn đánh giá E-learning tiếng Việt. Chọn 1 nhãn duy nhất (tich_cuc, trung_tinh, tieu_cuc, bo_qua):
- Chỉ gán tieu_cuc khi người dùng bực bội rõ ràng hoặc phản ánh lỗi nghiêm trọng làm gián đoạn việc học.
- Nếu câu có cả khen và chê cân bằng (ví dụ "nội dung hay nhưng giá hơi cao", "tạm ổn") hoặc mô tả sự thật trung lập, hãy chọn trung_tinh.
- Chỉ gán tich_cuc khi sắc thái khen chiếm ưu thế rõ rệt.
- Gán bo_qua nếu văn bản dưới 2 từ có nghĩa hoặc chỉ chứa ký tự đặc biệt."""


def majority_gold(annotators: dict[str, dict[str, str]]) -> tuple[dict[str, str], dict[str, int]]:
    """Gộp nhãn từ nhiều người theo đa số; loại dòng hòa phiếu hoặc đa số là bo_qua."""
    votes: dict[str, list[str]] = defaultdict(list)
    for labels in annotators.values():
        for item_id, label in labels.items():
            if label:
                votes[item_id].append(label)

    gold: dict[str, str] = {}
    ties_dropped = 0
    skipped = 0
    for item_id, labels in votes.items():
        counts = Counter(labels).most_common()
        if len(counts) > 1 and counts[0][1] == counts[1][1]:
            ties_dropped += 1
            continue
        winner = counts[0][0]
        if winner == SKIP:
            skipped += 1
            continue
        gold[item_id] = winner

    stats = {
        "items_labeled": len(votes),
        "gold_count": len(gold),
        "ties_dropped": ties_dropped,
        "skipped_bo_qua": skipped,
    }
    return gold, stats


def cohen_kappa(y_true: list[str], y_pred: list[str]) -> float:
    """Tính hệ số Cohen's kappa giữa hai chuỗi nhãn rời rạc (không phụ thuộc scikit-learn)."""
    n = len(y_true)
    if n == 0 or len(y_pred) != n:
        return 0.0
    p_o = sum(a == b for a, b in zip(y_true, y_pred)) / n
    labels = sorted(set(y_true) | set(y_pred))
    counts_a = Counter(y_true)
    counts_b = Counter(y_pred)
    p_e = sum((counts_a[lbl] / n) * (counts_b[lbl] / n) for lbl in labels)
    if p_e >= 1.0:
        return 1.0 if p_o == 1.0 else 0.0
    return round((p_o - p_e) / (1.0 - p_e), 4)


def _classification_metrics(y_true_ids: list[int], y_pred_ids: list[int]) -> dict[str, Any]:
    """Tính accuracy, macro-F1, F1 từng lớp và ma trận nhầm lẫn 3x3 (hàng=thật, cột=dự đoán)."""
    n = len(y_true_ids)
    matrix = [[0, 0, 0] for _ in range(3)]
    for yt, yp in zip(y_true_ids, y_pred_ids):
        if 0 <= yt < 3 and 0 <= yp < 3:
            matrix[yt][yp] += 1

    f1_per_class: dict[str, float] = {}
    for idx, name in enumerate(LABELS):
        tp = sum(1 for yt, yp in zip(y_true_ids, y_pred_ids) if yt == idx and yp == idx)
        fp = sum(1 for yt, yp in zip(y_true_ids, y_pred_ids) if yt != idx and yp == idx)
        fn = sum(1 for yt, yp in zip(y_true_ids, y_pred_ids) if yt == idx and yp != idx)
        denom = 2 * tp + fp + fn
        f1_per_class[name] = round((2 * tp / denom) if denom > 0 else 0.0, 4)

    accuracy = round(sum(yt == yp for yt, yp in zip(y_true_ids, y_pred_ids)) / n, 4) if n else 0.0
    macro_f1 = round(sum(f1_per_class.values()) / len(LABELS), 4)
    return {
        "macro_f1": macro_f1,
        "accuracy": accuracy,
        "f1_per_class": f1_per_class,
        "confusion": matrix,
    }


def evaluate_llm_against_human(human_gold: dict[str, str], llm_labels: dict[str, str]) -> dict[str, Any]:
    """Tính Cohen's kappa, tỷ lệ đồng ý, macro-F1, F1 từng lớp và ma trận nhầm lẫn giữa LLM và người."""
    common_ids = sorted(i for i in human_gold if i in llm_labels)
    if not common_ids:
        return {"n": 0, "kappa": None, "agree": None, "macro_f1": None, "accuracy": None,
                "f1_per_class": {}, "confusion": []}

    human_seq = [human_gold[i] for i in common_ids]
    llm_seq = [llm_labels[i] for i in common_ids]
    agree = round(sum(h == m for h, m in zip(human_seq, llm_seq)) / len(common_ids), 4)
    kappa_val = cohen_kappa(human_seq, llm_seq)

    y_true = [LABEL_TO_ID[h] for h in human_seq]
    y_pred = [LABEL_TO_ID.get(m, -1) for m in llm_seq]  # bo_qua (-1) tính sai khi tính F1 3 lớp
    cls_metrics = _classification_metrics(y_true, y_pred)

    return {
        "n": len(common_ids),
        "kappa": kappa_val,
        "agree": agree,
        "llm_bo_qua": sum(m == SKIP for m in llm_seq),
        **cls_metrics,
    }


def compare_prompts(
    human_gold: dict[str, str],
    prompt1_labels: dict[str, str],
    prompt2_labels: dict[str, str],
) -> dict[str, Any]:
    """So sánh 2 lời nhắc trên cùng tập con giao với nhãn người (G28) và chọn lời nhắc có kappa cao hơn."""
    shared = sorted(i for i in human_gold if i in prompt1_labels and i in prompt2_labels)
    sub_human = {i: human_gold[i] for i in shared}
    res1 = evaluate_llm_against_human(sub_human, {i: prompt1_labels[i] for i in shared})
    res2 = evaluate_llm_against_human(sub_human, {i: prompt2_labels[i] for i in shared})

    k1 = res1["kappa"] if res1["kappa"] is not None else -1.0
    k2 = res2["kappa"] if res2["kappa"] is not None else -1.0
    winner = "prompt_2" if k2 > k1 else "prompt_1"
    return {
        "n_shared": len(shared),
        "prompt_1": res1,
        "prompt_2": res2,
        "better_prompt": winner,
        "kappa_diff": round(k2 - k1, 4) if shared else None,
    }


def _load_csv_labels(path: Path) -> dict[str, str]:
    rows = _read(path)
    out: dict[str, str] = {}
    for row in rows:
        item_id = (row.get("item_id") or "").strip()
        sentiment = (row.get("sentiment") or "").strip()
        if item_id and sentiment:
            out[item_id] = sentiment
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Đo Cohen's kappa giữa LLM và nhãn người (D5)")
    parser.add_argument("--label-dir", type=Path, default=LABEL_DIR)
    parser.add_argument("--llm-gold", type=Path, default=None, help="Mặc định <label-dir>/llm_labels_gold.csv")
    parser.add_argument("--llm-prompt2", type=Path, default=None, help="CSV nhãn lời nhắc 2 (200 dòng, G28)")
    parser.add_argument("--meta", type=Path, default=None, help="Mặc định <label-dir>/llm_label_meta.json")
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "ml" / "d5_llm_agreement.json")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    from eval_human_gold import read_annotator

    ann_dir = args.label_dir / "gan_nhan_tung_nguoi"
    xlsx_files = sorted(p for p in ann_dir.glob("BoGanNhan_*.xlsx") if not p.name.startswith("~$"))
    if not xlsx_files:
        print(f"Không thấy tệp BoGanNhan_*.xlsx trong {ann_dir}", file=sys.stderr)
        return 2

    llm1_path = args.llm_gold or (args.label_dir / "llm_labels_gold.csv")
    if not llm1_path.is_file():
        print(f"Thiếu tệp nhãn LLM: {llm1_path} (xin từ nhóm trưởng để chạy thực tế)", file=sys.stderr)
        return 2

    annotators = {p.stem.removeprefix("BoGanNhan_"): read_annotator(p) for p in xlsx_files}
    human_gold, gold_stats = majority_gold(annotators)
    llm1 = _load_csv_labels(llm1_path)
    eval1 = evaluate_llm_against_human(human_gold, llm1)

    meta_path = args.meta or (args.label_dir / "llm_label_meta.json")
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else None

    payload: dict[str, Any] = {
        "run_at": datetime.now(timezone.utc).isoformat(),
        "gold_majority_stats": gold_stats,
        "llm_meta": meta,
        "prompt_1_full": eval1,
        "labels_order": LABELS,
    }

    prompt2_path = args.llm_prompt2 or (args.label_dir / "llm_labels_gold_prompt2_200.csv")
    if prompt2_path.is_file():
        llm2 = _load_csv_labels(prompt2_path)
        payload["prompt_comparison_200"] = compare_prompts(human_gold, llm1, llm2)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Tập vàng đa số: {gold_stats}")
    print(f"LLM Prompt 1 vs Người: n={eval1['n']}, kappa={eval1['kappa']}, agree={eval1['agree']}, "
          f"macro-F1={eval1['macro_f1']}, F1={eval1['f1_per_class']}")
    if "prompt_comparison_200" in payload:
        comp = payload["prompt_comparison_200"]
        print(f"So sánh 2 lời nhắc (n={comp['n_shared']}): "
              f"P1 kappa={comp['prompt_1']['kappa']} vs P2 kappa={comp['prompt_2']['kappa']} -> chọn {comp['better_prompt']}")
    print("Đã lưu:", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
