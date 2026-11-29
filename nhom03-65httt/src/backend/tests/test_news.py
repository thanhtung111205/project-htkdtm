"""API /news/summary: đếm bài báo và phân bố cảm xúc, không cần CSDL thật."""

from __future__ import annotations

import psycopg
from fastapi.testclient import TestClient

from app.api import news as news_module
from app.main import app

client = TestClient(app)


def test_summary_returns_total_and_platforms(monkeypatch):
    monkeypatch.setattr(news_module, "resolve_database_url", lambda: "postgresql://mock")
    rows = [("ELSA Speak", "trong_nuoc", 40, 10, 28, 2), ("DUOLINGO", "quoc_te", 30, 12, 15, 3)]
    monkeypatch.setattr(news_module, "fetch_news_summary", lambda url: (65, rows))

    body = client.get("/api/v1/news/summary").json()

    assert body["total_articles"] == 65
    assert body["platforms"][0] == {"platform_name": "ELSA Speak", "platform_group": "trong_nuoc",
                                    "articles": 40, "positive": 10, "neutral": 28, "negative": 2}


def test_summary_without_database_returns_503(monkeypatch):
    monkeypatch.setattr(news_module, "resolve_database_url", lambda: "")
    assert client.get("/api/v1/news/summary").status_code == 503


def test_summary_database_error_returns_503(monkeypatch):
    monkeypatch.setattr(news_module, "resolve_database_url", lambda: "postgresql://mock")

    def boom(url):
        raise psycopg.OperationalError("down")

    monkeypatch.setattr(news_module, "fetch_news_summary", boom)
    assert client.get("/api/v1/news/summary").status_code == 503
