"""Kiểm thử phần quyết định và đọc gói của import_dashboards.py (không cần Superset)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SUPERSET_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SUPERSET_DIR))

import import_dashboards as imp  # noqa: E402


def test_repo_bundle_has_the_six_dashboards_and_is_marked_as_assets():
    contents = imp.read_bundle(SUPERSET_DIR / "dashboards")
    assert "type: assets" in contents["metadata.yaml"]
    assert imp.bundle_slugs(contents) == {"tong-quan-bhi", "so-sanh-nen-tang", "phan-tich-khia-canh",
                                          "su-kien-bien-dong", "du-bao-khuyen-nghi", "suc-khoe-pipeline"}


def test_hash_ignores_export_time_but_not_content():
    a = {"metadata.yaml": "timestamp: 1", "charts/x.yaml": "a: 1"}
    assert imp.bundle_hash(a) == imp.bundle_hash({**a, "metadata.yaml": "timestamp: 2"})
    assert imp.bundle_hash(a) != imp.bundle_hash({**a, "charts/x.yaml": "a: 2"})


@pytest.mark.parametrize(("mode", "skip", "stored", "existing", "expected"), [
    ("auto", False, None, set(), True),          # máy mới
    ("auto", False, "h", {"a"}, False),          # đã đúng bản
    ("auto", False, "cu", {"a"}, True),          # kho đổi
    ("auto", False, "h", set(), True),           # bị xóa mất dashboard
    ("auto", True, "cu", set(), False),          # người dùng đánh dấu không nhập
    ("force", True, "h", {"a"}, True),
    ("off", False, None, set(), False),
])
def test_decide(mode, skip, stored, existing, expected):
    go, reason = imp.decide(mode, skip, stored, "h", {"a"}, existing)
    assert go is expected and reason
