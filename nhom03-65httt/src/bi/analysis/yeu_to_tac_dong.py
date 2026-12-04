"""I5: tỷ lệ đánh giá chê từng khía cạnh ảnh hưởng bao nhiêu đến Sentiment Index và BHI.

Đơn vị quan sát: nền tảng x tháng có từ MIN_REVIEWS đánh giá. Biến giải thích: tỷ lệ phần trăm đánh giá trong tháng
bị M2 gán tiêu cực ở từng khía cạnh (tính trên mọi đánh giá của tháng, nên khía cạnh ít được nhắc vẫn có giá trị).
Hiệu ứng "trong nền tảng": mọi biến trừ trung bình của chính nền tảng đó, để khác biệt cố định giữa các nền tảng
không bị tính thành tác động. Hồi quy bình phương tối thiểu; khoảng tin cậy 95% bằng bootstrap 1.000 lần, hạt cố định.

Giới hạn: Sentiment Index (M1) và nhãn khía cạnh (M2) cùng đọc một văn bản nên tương quan một phần là cơ học;
kết quả KHÔNG chứng minh quan hệ nhân quả.

    python src/bi/analysis/yeu_to_tac_dong.py [--dry-run]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Sequence

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src" / "etl"))

ASPECTS = ("Technical", "Academic", "Customer Service", "Pricing")
TARGETS = ("sentiment_index", "bhi")
MIN_REVIEWS = 30
BOOTSTRAP = 1000
SEED = 42

_PANEL_SQL = """
SELECT v.platform_name, v.month_start, v.new_review_count, v.sentiment_index, v.bhi,
       d.aspect_name, count(ra.review_key) AS negative
FROM dw.v_platform_month v
CROSS JOIN (SELECT aspect_key, aspect_name FROM dw.dim_aspect WHERE aspect_name = ANY(%(aspects)s)) d
LEFT JOIN (SELECT a.platform_key, date_trunc('month', t.full_date)::date AS month_start, a.aspect_key, a.review_key
           FROM dw.fact_review_aspect a JOIN dw.dim_time t USING (time_key)
           WHERE a.sentiment_label = 'tieu_cuc') ra
       ON ra.platform_key = v.platform_key AND ra.month_start = v.month_start AND ra.aspect_key = d.aspect_key
WHERE v.new_review_count >= %(min)s AND v.sentiment_index IS NOT NULL AND v.bhi IS NOT NULL
  AND v.month_start < date_trunc('month', (now() AT TIME ZONE 'Asia/Ho_Chi_Minh'))::date
GROUP BY 1, 2, 3, 4, 5, 6
ORDER BY 1, 2, 6
"""


def build_panel(rows: Sequence[tuple]) -> tuple[list[str], np.ndarray, dict[str, np.ndarray]]:
    """Gom dòng SQL thành (tên nền tảng mỗi quan sát, ma trận tỷ lệ phần trăm theo ASPECTS, giá trị hai chỉ số)."""
    cells: dict[tuple, dict[str, Any]] = {}
    for platform, month, reviews, si, bhi, aspect, negative in rows:
        item = cells.setdefault((platform, month), {"si": float(si), "bhi": float(bhi), "x": dict.fromkeys(ASPECTS, 0.0)})
        item["x"][aspect] = 100.0 * float(negative) / float(reviews)
    keys = sorted(cells)
    x = np.array([[cells[k]["x"][a] for a in ASPECTS] for k in keys], float).reshape(len(keys), len(ASPECTS))
    y = {"sentiment_index": np.array([cells[k]["si"] for k in keys], float),
         "bhi": np.array([cells[k]["bhi"] for k in keys], float)}
    return [k[0] for k in keys], x, y


def within(groups: Sequence[str], values: np.ndarray) -> np.ndarray:
    """Trừ trung bình theo nhóm (nền tảng)."""
    out = np.array(values, float)
    names = np.array(groups)
    for name in np.unique(names):
        mask = names == name
        out[mask] -= out[mask].mean(axis=0)
    return out


def fit(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    return np.linalg.lstsq(x, y, rcond=None)[0]


def estimate(groups: Sequence[str], x: np.ndarray, y: np.ndarray, samples: int = BOOTSTRAP,
             seed: int = SEED) -> list[dict[str, float]]:
    """Hệ số trong nền tảng của từng cột x, kèm khoảng tin cậy bootstrap (lấy lại quan sát trong từng nền tảng)."""
    xw, yw = within(groups, x), within(groups, y)
    coef = fit(xw, yw)
    total = float((yw ** 2).sum())
    r2 = 1.0 - float(((yw - xw @ coef) ** 2).sum()) / total if total > 0 else 0.0
    rng = np.random.default_rng(seed)
    names = np.array(groups)
    index_by_group = [np.flatnonzero(names == g) for g in np.unique(names)]
    draws = np.empty((samples, x.shape[1]))
    for i in range(samples):
        pick = np.concatenate([rng.choice(idx, size=len(idx), replace=True) for idx in index_by_group])
        g = names[pick]
        draws[i] = fit(within(g, x[pick]), within(g, y[pick]))
    low, high = np.percentile(draws, [2.5, 97.5], axis=0)
    sd_x, sd_y = xw.std(axis=0), yw.std()
    beta = np.where(sd_y > 0, coef * sd_x / (sd_y if sd_y > 0 else 1), 0.0)
    return [{"effect": float(coef[j]), "ci_low": float(low[j]), "ci_high": float(high[j]),
             "beta_std": float(beta[j]), "r2": r2} for j in range(x.shape[1])]


def run(conn, samples: int = BOOTSTRAP) -> list[dict[str, Any]]:
    """Tính và ghi lại dw.fact_driver_impact; không commit. Chưa đủ dữ liệu thì trả danh sách rỗng và giữ bảng cũ."""
    with conn.cursor() as cur:
        cur.execute(_PANEL_SQL, {"aspects": list(ASPECTS), "min": MIN_REVIEWS})
        groups, x, y = build_panel(cur.fetchall())
        if len(groups) < 10 * len(ASPECTS) or x.sum() == 0:
            return []
        results = []
        for target in TARGETS:
            for aspect, item in zip(ASPECTS, estimate(groups, x, y[target], samples)):
                results.append({"target": target, "aspect": aspect, "n_rows": len(groups),
                                "n_platforms": len(set(groups)), **item})
        cur.execute("DELETE FROM dw.fact_driver_impact")
        for r in results:
            cur.execute(
                "INSERT INTO dw.fact_driver_impact (target, aspect_name, effect, ci_low, ci_high, beta_std, n_rows, "
                "n_platforms, r2) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (r["target"], r["aspect"], round(r["effect"], 4), round(r["ci_low"], 4), round(r["ci_high"], 4),
                 round(r["beta_std"], 4), r["n_rows"], r["n_platforms"], round(r["r2"], 4)))
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="I5: yếu tố tác động lên SI và BHI")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    from common import connect

    with connect() as conn:
        results = run(conn)
        conn.rollback() if args.dry_run else conn.commit()
    for r in results:
        print(f"{r['target']:16s} {r['aspect']:17s} {r['effect']:+8.3f} [{r['ci_low']:+.3f}; {r['ci_high']:+.3f}] "
              f"beta {r['beta_std']:+.3f}  n={r['n_rows']} R2={r['r2']:.3f}")
    print(f"Yếu tố tác động: {len(results)} dòng{' (dry-run)' if args.dry_run else ''}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
