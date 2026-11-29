"""Cấp guest token để website nhúng dashboard Superset không cần đăng nhập Superset (HA5, tiêu chí chấm c).

Luồng: website (đã đăng nhập JWT) gọi GET /api/v1/superset/guest-token?slug=...; API đăng nhập Superset bằng tài khoản
quản trị (chỉ nằm ở máy chủ), tra uuid nhúng của dashboard, xin guest token ngắn hạn rồi trả về. Website đưa token vào
@superset-ui/embedded-sdk. Tài khoản quản trị Superset không bao giờ xuống trình duyệt.
"""

from __future__ import annotations

import http.cookiejar
import json
import threading
import time
import urllib.error
import urllib.request

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.security import require_user
from app.schemas.auth import UserOut

router = APIRouter(prefix="/api/v1/superset", tags=["Superset"])

SLUGS = (
    "tong-quan-bhi",
    "so-sanh-nen-tang",
    "phan-tich-khia-canh",
    "su-kien-bien-dong",
    "du-bao-khuyen-nghi",
    "suc-khoe-pipeline",
)


class GuestTokenOut(BaseModel):
    slug: str
    embedded_id: str
    token: str
    superset_domain: str


class SupersetError(RuntimeError):
    pass


class SupersetClient:
    """Phiên REST tới Superset, giữ cookie (CSRF cần cookie phiên) và access token trong vài phút."""

    def __init__(self, base_url: str, username: str, password: str, timeout: float = 10.0):
        self.base_url = base_url.rstrip("/")
        self.username = username
        self.password = password
        self.timeout = timeout
        self._lock = threading.Lock()
        self._token: str | None = None
        self._token_at = 0.0
        self._opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self._embedded: dict[str, str] = {}

    def _request(self, method: str, path: str, body: dict | None = None, headers: dict | None = None) -> dict:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(self.base_url + path, data=data, method=method)
        request.add_header("Content-Type", "application/json")
        request.add_header("Referer", self.base_url)
        for key, value in (headers or {}).items():
            request.add_header(key, value)
        try:
            with self._opener.open(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8") or "{}")
        except urllib.error.HTTPError as exc:
            raise SupersetError(f"Superset trả {exc.code} tại {path}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise SupersetError(f"Không kết nối được Superset ({type(exc).__name__})") from exc

    def _auth(self) -> dict[str, str]:
        if self._token is None or time.monotonic() - self._token_at > 600:
            result = self._request("POST", "/api/v1/security/login", {
                "username": self.username, "password": self.password, "provider": "db", "refresh": False,
            })
            self._token = result.get("access_token")
            if not self._token:
                raise SupersetError("Đăng nhập Superset không trả access_token")
            self._token_at = time.monotonic()
        return {"Authorization": f"Bearer {self._token}"}

    def embedded_id(self, slug: str) -> str:
        if slug not in self._embedded:
            result = self._request("GET", f"/api/v1/dashboard/{slug}/embedded", headers=self._auth())
            uuid = (result.get("result") or {}).get("uuid")
            if not uuid:
                raise SupersetError(f"Dashboard {slug} chưa bật nhúng (chạy setup_embedded.py)")
            self._embedded[slug] = uuid
        return self._embedded[slug]

    def guest_token(self, slug: str, username: str) -> tuple[str, str]:
        with self._lock:
            try:
                return self._guest_token(slug, username)
            except SupersetError:
                # access token hết hạn hoặc Superset khởi động lại: đăng nhập lại một lần
                self._token = None
                self._embedded.pop(slug, None)
                return self._guest_token(slug, username)

    def _guest_token(self, slug: str, username: str) -> tuple[str, str]:
        auth = self._auth()
        uuid = self.embedded_id(slug)
        csrf = self._request("GET", "/api/v1/security/csrf_token/", headers=auth).get("result")
        result = self._request("POST", "/api/v1/security/guest_token/", {
            "user": {"username": f"web_{username}", "first_name": username, "last_name": "EduVision"},
            "resources": [{"type": "dashboard", "id": uuid}],
            "rls": [],
        }, headers={**auth, "X-CSRFToken": csrf or ""})
        token = result.get("token")
        if not token:
            raise SupersetError("Superset không trả guest token")
        return uuid, token


_client: SupersetClient | None = None


def get_client() -> SupersetClient:
    global _client
    settings = get_settings()
    if not settings.superset_admin_password:
        raise HTTPException(status_code=503, detail="Chưa cấu hình SUPERSET_ADMIN_PASSWORD cho API")
    if _client is None or _client.base_url != settings.superset_url.rstrip("/"):
        _client = SupersetClient(settings.superset_url, settings.superset_admin_user, settings.superset_admin_password)
    return _client


@router.get("/guest-token", response_model=GuestTokenOut, summary="Guest token để nhúng một dashboard Superset")
def guest_token(
    slug: str = Query(description="Slug dashboard, ví dụ tong-quan-bhi"),
    user: UserOut = Depends(require_user),
    client: SupersetClient = Depends(get_client),
) -> GuestTokenOut:
    if slug not in SLUGS:
        raise HTTPException(status_code=404, detail="Không có dashboard này")
    try:
        embedded_id, token = client.guest_token(slug, user.username)
    except SupersetError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return GuestTokenOut(slug=slug, embedded_id=embedded_id, token=token,
                         superset_domain=get_settings().superset_public_url.rstrip("/"))
