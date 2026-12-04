"""Kiểm thử bộ chấm D8: đọc số kiểu Việt Nam và chấm câu hỏi tên."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))

from cham_d8 import judge, numbers  # noqa: E402

NAMES = ["DUOLINGO", "ELSA Speak", "Khan Academy"]


def test_numbers_understand_vietnamese_format_and_skip_dates():
    assert numbers("Tháng 10/2026 có 1.253 đánh giá, tỷ lệ 38,9% và SI -8,9.") == [1253.0, 38.9, -8.9]


def test_judging():
    assert judge(65.4, "BHI là 65,4 điểm", 0.5, NAMES) and not judge(65.4, "BHI là 72", 0.5, NAMES)
    assert judge("Khan Academy", "Khan Academy cao nhất, sau đó DUOLINGO", 0, NAMES)
    assert not judge("Khan Academy", "DUOLINGO cao nhất, Khan Academy thấp hơn", 0, NAMES)
    assert judge("quốc tế", "Nhóm quốc tế có Sentiment Index cao hơn nhóm trong nước.", 0, NAMES)
    assert not judge("quốc tế", "Nhóm trong nước cao hơn.", 0, NAMES)
    assert judge("DUOLINGO", "- ELSA Speak: SI 22. - DUOLINGO: SI 29,8.\nTheo Sentiment Index, DUOLINGO đang tích cực hơn.",
                 0, NAMES, "so_sanh_nen_tang")
    assert not judge("DUOLINGO", "ELSA Speak cao hơn DUOLINGO.", 0, NAMES, "so_sanh_nen_tang")
    assert judge("quốc tế", "Theo Sentiment Index, nhóm **quốc tế** cao hơn nhóm trong nước 15,8 điểm.", 0, NAMES)
