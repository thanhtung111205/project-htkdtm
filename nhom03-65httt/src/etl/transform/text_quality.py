"""Làm sạch nâng cao theo đề cương mục 6 (G5, G6). Hàm thuần, không cần CSDL.

- strip_html: bỏ thẻ HTML và giải mã thực thể (&amp;, &#39;...) mà một số nguồn (YouTube, báo) trả về.
- squeeze_repeats: rút ký tự lặp ("quáaaaa" -> "quáa", "!!!!!" -> "!!") để tránh nhiễu.
- normalize_for_model: bản chuẩn hóa cho mô hình: chữ thường, từ viết tắt/teencode thành từ đầy đủ ("ko" -> "không"),
  emoji thành từ cảm xúc ("😍" -> " tuyệt_vời "). Văn bản gốc đã làm sạch vẫn giữ ở clean.review_text.text.
- quality_flag: ok, qua_ngan (dưới 2 từ có nghĩa), ky_tu_lap (một ký tự lặp chiếm phần lớn), chi_emoji.
- split_sentences: tách câu và mệnh đề tương phản ("..., nhưng ...") phục vụ ABSA.
- simhash64 / find_near_duplicates: phát hiện đánh giá gần giống (khác dấu câu, vài từ) mà băm chính xác bỏ sót.
"""

from __future__ import annotations

import hashlib
import html
import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterable

_TAG = re.compile(r"<[^>]{1,200}>")
_BR = re.compile(r"<\s*br\s*/?\s*>", re.IGNORECASE)
_REPEAT = re.compile(r"(.)\1{2,}", re.DOTALL)
_RUNS = re.compile(r"(.)\1+", re.DOTALL)
_SPACES = re.compile(r"\s+")
_WORD = re.compile(r"[^\W\d_]+", re.UNICODE)

# Teencode và viết tắt phổ biến trong đánh giá tiếng Việt (chỉ thay khi đứng riêng thành một từ).
ABBREVIATIONS: dict[str, str] = {
    "ko": "không", "k": "không", "kh": "không", "khong": "không", "hok": "không", "hong": "không", "hk": "không",
    "dc": "được", "đc": "được", "duoc": "được", "dk": "được", "đk": "được",
    "vs": "với", "j": "gì", "z": "vậy", "v": "vậy", "dz": "vậy",
    "bt": "bình thường", "bth": "bình thường", "nt": "nhắn tin", "ns": "nói",
    "mn": "mọi người", "mng": "mọi người", "mk": "mình", "mik": "mình",
    "ad": "quản trị viên", "app": "ứng dụng", "ap": "ứng dụng", "ok": "ổn", "oke": "ổn", "okela": "ổn",
    "tks": "cảm ơn", "thanks": "cảm ơn", "thank": "cảm ơn", "ty": "cảm ơn", "cám": "cảm",
    "nma": "nhưng mà", "nhma": "nhưng mà", "r": "rồi", "ròi": "rồi", "đag": "đang", "dag": "đang",
    "trc": "trước", "sp": "sản phẩm", "cskh": "chăm sóc khách hàng", "gv": "giáo viên", "hs": "học sinh",
    "ng": "người", "nguoi": "người", "lm": "làm", "wa": "quá", "qa": "quá", "qá": "quá",
    "iu": "yêu", "thik": "thích", "thjk": "thích", "lun": "luôn", "luon": "luôn",
    "đt": "điện thoại", "dt": "điện thoại", "fb": "facebook", "pr": "quảng cáo", "qc": "quảng cáo",
}
# Emoji thường gặp -> từ cảm xúc (gạch dưới để PhoBERT giữ thành một token).
EMOJI_WORDS: dict[str, str] = {
    "😍": "tuyệt_vời", "🥰": "tuyệt_vời", "❤": "yêu_thích", "❤️": "yêu_thích", "💯": "tuyệt_vời", "👍": "tốt",
    "👌": "tốt", "🔥": "tuyệt_vời", "😊": "vui", "🙂": "vui", "😄": "vui", "😁": "vui", "😀": "vui", "😃": "vui",
    "🤩": "tuyệt_vời", "⭐": "sao", "🌟": "sao", "👏": "khen", "🙏": "cảm_ơn", "😂": "buồn_cười", "🤣": "buồn_cười",
    "😢": "buồn", "😭": "buồn", "😞": "thất_vọng", "😔": "thất_vọng", "🙁": "thất_vọng", "☹": "thất_vọng",
    "😡": "tức_giận", "😠": "tức_giận", "🤬": "tức_giận", "👎": "tệ", "💩": "tệ", "😤": "bực_mình", "😒": "chán",
    "🤔": "phân_vân", "😐": "bình_thường", "😑": "bình_thường",
}
_EMOJI_RANGE = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF\U0000FE0F\U0000200D]", re.UNICODE
)
_CONTRAST = re.compile(r"\s*(?:,\s*)?\b(nhưng|tuy nhiên|nhưng mà|song|mặc dù|tuy|có điều)\b\s*", re.IGNORECASE)
_SENT_END = re.compile(r"(?<=[.!?…])\s+|\n+|(?<=[.!?…])(?=[A-ZÀ-Ỹ])")


def strip_html(text: str) -> str:
    """Bỏ thẻ HTML, đổi <br> thành xuống dòng, giải mã thực thể HTML."""
    if not text or ("<" not in text and "&" not in text):
        return text or ""
    text = _BR.sub("\n", text)
    text = _TAG.sub(" ", text)
    return html.unescape(text)


def squeeze_repeats(text: str) -> str:
    """Rút chuỗi một ký tự lặp từ 3 lần trở lên còn 2 lần."""
    return _REPEAT.sub(r"\1\1", text)


def emoji_to_words(text: str) -> str:
    for emoji, word in EMOJI_WORDS.items():
        if emoji in text:
            text = text.replace(emoji, f" {word} ")
    return _EMOJI_RANGE.sub(" ", text)


def expand_abbreviations(text: str) -> str:
    def repl(match: re.Match) -> str:
        word = match.group(0)
        return ABBREVIATIONS.get(word.casefold(), word)

    return _WORD.sub(repl, text)


def normalize_for_model(text: str) -> str:
    """Bản chuẩn hóa cho mô hình: HTML, ký tự lặp, emoji, viết tắt, chữ thường, khoảng trắng."""
    text = unicodedata.normalize("NFC", strip_html(text or ""))
    text = squeeze_repeats(emoji_to_words(text))
    text = expand_abbreviations(text.casefold())
    return _SPACES.sub(" ", text).strip()


def meaningful_words(text: str) -> list[str]:
    return [w for w in _WORD.findall(emoji_to_words(text)) if len(w) > 1 or w.casefold() in {"k", "j", "v", "z"}]


def quality_flag(text: str) -> str:
    """ok | qua_ngan | ky_tu_lap | chi_emoji (đề cương: bỏ đánh giá quá ngắn hoặc ký tự lặp)."""
    stripped = _SPACES.sub("", text or "")
    if not stripped:
        return "qua_ngan"
    letters = _WORD.findall(text)
    if not letters and _EMOJI_RANGE.search(text):
        return "chi_emoji"
    collapsed = _RUNS.sub(lambda m: m.group(1), stripped.casefold())
    if len(collapsed) >= 4 and len(set(collapsed)) <= 2:
        return "ky_tu_lap"  # "hahahaha", "hihihi", "ababab": hai ký tự luân phiên; "tốttt" vẫn là từ "tốt"
    if len(meaningful_words(text)) < 2:
        return "qua_ngan"
    return "ok"


def split_sentences(text: str) -> list[str]:
    """Tách câu theo dấu kết câu và xuống dòng, rồi tách mệnh đề quanh từ nối tương phản (giữ từ nối ở mệnh đề sau)."""
    parts: list[str] = []
    for sentence in _SENT_END.split(text or ""):
        sentence = sentence.strip(" ,;")
        if not sentence:
            continue
        pieces = _CONTRAST.split(sentence)
        current = pieces[0].strip(" ,;")
        if current:
            parts.append(current)
        for i in range(1, len(pieces), 2):
            clause = f"{pieces[i]} {pieces[i + 1].strip(' ,;')}".strip() if i + 1 < len(pieces) else pieces[i]
            if clause:
                parts.append(clause)
    return parts


# ---------------------------------------------------------------- gần trùng
def _shingles(text: str, k: int = 3) -> list[str]:
    """Shingle 3 từ trên phần CHỮ (bỏ emoji, rút ký tự lặp, mở viết tắt, gộp từ lặp liền nhau) để emoji không lấn át."""
    raw = _WORD.findall(squeeze_repeats(strip_html(text or "")).casefold())
    words: list[str] = []
    for word in (ABBREVIATIONS.get(w, w) for w in raw):
        if not words or words[-1] != word:
            words.append(word)
    if len(words) < k:
        return [" ".join(words)] if words else []
    return [" ".join(words[i:i + k]) for i in range(len(words) - k + 1)]


def word_count(text: str) -> int:
    """Số từ chữ cái sau khi gộp từ lặp liền nhau (dùng làm điều kiện xét gần trùng)."""
    return len(_shingles(text, k=1))


def simhash64(text: str) -> int:
    weights = [0] * 64
    for shingle in _shingles(text):
        h = int.from_bytes(hashlib.blake2b(shingle.encode("utf-8"), digest_size=8).digest(), "big")
        for bit in range(64):
            weights[bit] += 1 if h >> bit & 1 else -1
    return sum(1 << bit for bit in range(64) if weights[bit] > 0)


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def find_near_duplicates(items: Iterable[tuple[int, str]], max_distance: int = 3, min_words: int = 6) -> dict[int, int]:
    """items: (khóa, văn bản) theo thứ tự thời gian. Trả {khóa: khóa bản gốc sớm nhất gần giống}.

    Chỉ xét văn bản từ min_words từ trở lên (câu ngắn kiểu "rất hay" trùng nhau là tự nhiên, không phải sao chép).
    Chia 64 bit thành 4 dải 16 bit: hai văn bản cách nhau tối đa 3 bit chắc chắn trùng ít nhất một dải.
    """
    buckets: dict[tuple[int, int], list[tuple[int, int]]] = defaultdict(list)
    result: dict[int, int] = {}
    for key, text in items:
        if word_count(text) < min_words:
            continue
        fingerprint = simhash64(text)
        bands = [(band, fingerprint >> (16 * band) & 0xFFFF) for band in range(4)]
        original = None
        for band in bands:
            for other_key, other_fp in buckets[band]:
                if hamming(fingerprint, other_fp) <= max_distance:
                    original = other_key if original is None else min(original, other_key)
        if original is not None:
            result[key] = result.get(original, original)
        for band in bands:
            buckets[band].append((key, fingerprint))
    return result
