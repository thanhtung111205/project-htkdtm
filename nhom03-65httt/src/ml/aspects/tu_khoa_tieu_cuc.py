"""D24: cụm từ nổi bật trong đánh giá tiếng Việt bị M1 gán tiêu cực, theo nền tảng, ghi dw.fact_negative_keyword.

Tách từ bằng underthesea để giữ cụm như "đăng nhập", "quảng cáo"; ứng viên là một hoặc hai từ liền nhau, bỏ từ dừng
tiếng Việt và tên nền tảng. Mỗi đánh giá chỉ đếm một cụm một lần. TF-IDF coi mỗi nền tảng là một tài liệu, nên cụm
xuất hiện ở mọi nền tảng bị hạ điểm và vấn đề riêng của từng nơi nổi lên. Chỉ lưu cụm từ và số đếm.

    python src/ml/aspects/tu_khoa_tieu_cuc.py [--dry-run]
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Callable, Iterable, Sequence

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src" / "etl"))

TOP_PER_PLATFORM = 20
MIN_REVIEWS_PER_KEYWORD = 3

STOPWORDS = frozenset("""
a à ạ á ai anh ấy ba bác bạn bài bản bằng bao bảo bây_giờ bên bị biết bình bộ bởi cả các cái cần càng chả chẳng chỉ chị
chiếc cho chứ chưa chuyện có có_thể còn cô cũng cùng của cứ dành dạy dù dùng dụng đã đang đánh_giá đâu đây đấy đến đều đi
điều đó được đúng em gần giờ giúp hay hết hoàn_toàn học hơn khi không kể là làm lại lần lên lúc luôn mà mấy mình mỗi một
mới muốn nào này nay nên nếu ngày ngoài người nhá nhé nhỉ nhiều như nhưng những nó nữa ở ô ông phải phần qua quá ra rằng
rất rồi sao sau sẽ so tại tạo thật thấy thế thêm thì thích thôi thử tiếp tới toàn tôi tốt trên trong trước từ từng tuy
ứng_dụng app và vài vào vẫn vậy về vì việc với vui xin xong ý ơi ừ nói gì đó_là khá lắm hơi bé con mẹ bố cháu ad admin
game phim video kênh clip chú thằng bọn tụi tui tao mày quài lon năm nghe xem hiểu tuyệt_vời ok oke ko k đc dc vs j r cx mn ạk
""".split())

_TOKEN_OK = re.compile(r"^[^\W\d_]+(?:_[^\W\d_]+)*$", re.UNICODE)


def candidates(tokens: Sequence[str], banned: frozenset[str]) -> set[str]:
    """Cụm một hoặc hai từ (đã tách từ, từ ghép nối bằng gạch dưới). Cụm hai từ chỉ lấy khi cả hai đều có nghĩa."""
    useful = [t if _TOKEN_OK.match(t) and len(t) >= 2 and t not in STOPWORDS and t not in banned else None for t in tokens]
    out = {t for t in useful if t and ("_" in t or len(t) >= 3)}
    out |= {f"{a} {b}" for a, b in zip(useful, useful[1:]) if a and b and a != b}
    return {c.replace("_", " ") for c in out}


def platform_words(names: Iterable[str]) -> frozenset[str]:
    words: set[str] = set()
    for name in names:
        low = name.lower()
        words |= {low.replace(" ", "_"), low.replace(" ", ""), *low.split()}
    return frozenset(words | {"elsa", "duo", "doulingo", "dulingo", "vuihoc", "vui_học", "hocmai", "học_mãi", "monkey",
                              "junior", "khan", "academy", "speak"})


def rank(documents: dict[str, list[set[str]]], top: int = TOP_PER_PLATFORM,
         minimum: int = MIN_REVIEWS_PER_KEYWORD) -> dict[str, list[tuple[str, int, float]]]:
    """documents: nền tảng -> danh sách tập cụm của từng đánh giá. Trả nền tảng -> [(cụm, số đánh giá, tfidf)]."""
    counts = {name: Counter(c for review in reviews for c in review) for name, reviews in documents.items()}
    spread = Counter(c for counter in counts.values() for c, n in counter.items() if n >= minimum)
    total = len(documents)
    result = {}
    for name, counter in counts.items():
        size = len(documents[name]) or 1
        scored = [(c, n, (n / size) * (math.log((1 + total) / (1 + spread[c])) + 0.3))
                  for c, n in counter.items() if n >= minimum]
        scored.sort(key=lambda x: (-x[2], -x[1], x[0]))
        picked: list[tuple[str, int, float]] = []
        for item in scored:
            # bỏ cụm ngắn đã nằm trọn trong cụm đã chọn với số đếm gần bằng ("quảng" bên trong "xem quảng cáo")
            if any(f" {item[0]} " in f" {p[0]} " and p[1] >= 0.8 * item[1] for p in picked):
                continue
            picked.append(item)
            if len(picked) == top:
                break
        result[name] = picked
    return result


def default_tokenizer() -> Callable[[str], list[str]]:
    from underthesea import word_tokenize

    return lambda text: word_tokenize(" ".join(text.split()), format="text").lower().split()


def run(conn, tokenize: Callable[[str], list[str]] | None = None) -> int:
    """Tính lại toàn bộ từ khóa; không commit. Trả số dòng ghi."""
    tokenize = tokenize or default_tokenizer()
    with conn.cursor() as cur:
        cur.execute("SELECT platform_key, platform_name FROM dw.dim_platform")
        names = dict(cur.fetchall())
        banned = platform_words(names.values())
        cur.execute(
            """
            SELECT f.platform_key, c.text
            FROM dw.fact_review f
            JOIN dw.fact_review_sentiment s ON s.review_key = f.review_key AND s.sentiment_label = 'tieu_cuc'
            JOIN clean.review_text c ON c.review_key = f.review_key
            WHERE c.lang_guess = 'vi' AND coalesce(c.quality_flag, 'ok') = 'ok' AND c.near_dup_of IS NULL
            """)
        documents: dict[int, list[set[str]]] = defaultdict(list)
        for platform_key, text in cur.fetchall():
            documents[platform_key].append(candidates(tokenize(text or ""), banned))
        ranked = rank(documents)
        cur.execute("DELETE FROM dw.fact_negative_keyword")
        written = 0
        for platform_key, items in ranked.items():
            for position, (keyword, count, score) in enumerate(items, 1):
                cur.execute("INSERT INTO dw.fact_negative_keyword (platform_key, keyword, review_count, tfidf, keyword_rank) "
                            "VALUES (%s, %s, %s, %s, %s)", (platform_key, keyword, count, round(score, 6), position))
                written += 1
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="D24: từ khóa tiêu cực theo nền tảng")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    from common import connect

    with connect() as conn:
        written = run(conn)
        with conn.cursor() as cur:
            cur.execute("SELECT p.platform_name, string_agg(k.keyword || ' (' || k.review_count || ')', ', ' ORDER BY k.keyword_rank) "
                        "FROM dw.fact_negative_keyword k JOIN dw.dim_platform p USING (platform_key) GROUP BY 1 ORDER BY 1")
            for name, text in cur.fetchall():
                print(f"{name}: {text}")
        conn.rollback() if args.dry_run else conn.commit()
    print(f"Từ khóa: {written} dòng{' (dry-run)' if args.dry_run else ''}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
