"""Điểm vào của API FastAPI (EduVision BI, nhóm 03)."""

import threading

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    admin_data,
    admin_logs,
    alerts,
    anomaly,
    aspects,
    auth,
    chat,
    feedback,
    follows,
    forecast,
    health,
    interest,
    kpi,
    news,
    platforms,
    predict,
    recommendations,
    refresh,
    reviews,
    sentiment,
    superset,
    users,
)
from app.core.config import get_settings
from app.services import sentiment as sentiment_service


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="EduVision BI API",
        description="API phục vụ website, n8n và Superset. M1 cảm xúc, M2 khía cạnh và chatbot tầng 1 dùng các mô hình đã tích hợp khi checkpoint khả dụng.",
        version="0.1.0",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        # PATCH cho đổi trạng thái cảnh báo (/alerts/{id}/status); thiếu thì trình duyệt chặn ở bước preflight.
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["*"],
    )
    app.include_router(health.router)
    app.include_router(platforms.router)
    app.include_router(predict.router)
    app.include_router(aspects.router)
    app.include_router(auth.router)
    app.include_router(reviews.router)
    app.include_router(forecast.router)
    app.include_router(anomaly.router)
    app.include_router(interest.router)
    app.include_router(sentiment.router)
    app.include_router(chat.router)
    app.include_router(feedback.router)
    app.include_router(recommendations.router)
    app.include_router(kpi.router)
    app.include_router(alerts.router)
    app.include_router(refresh.router)
    app.include_router(news.router)
    app.include_router(users.router)
    app.include_router(admin_data.router)
    app.include_router(admin_logs.router)
    app.include_router(follows.router)
    app.include_router(superset.router)

    @app.on_event("startup")
    def warm_up_m1() -> None:
        if settings.m1_warmup:
            threading.Thread(target=sentiment_service.warm_up, daemon=True).start()

    return app


app = create_app()
