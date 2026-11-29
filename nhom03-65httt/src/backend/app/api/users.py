"""Đăng ký tài khoản và quản lý người dùng (G13, đề cương mục 11).

- POST /api/v1/auth/register: ai cũng đăng ký được, luôn nhận vai trò viewer. Tắt bằng AUTH_ALLOW_REGISTER=false.
- GET/PATCH /api/v1/users: chỉ Admin; đổi vai trò, khóa/mở khóa, đặt lại mật khẩu. Không xóa cứng để giữ lịch sử.
"""

from __future__ import annotations

from datetime import datetime
import os
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.core.security import hash_password, require_admin
from app.schemas.auth import UserOut
from app.services import users as user_store

router = APIRouter(tags=["Người dùng"])


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=40, description="Chữ thường không dấu, số, dấu chấm, gạch dưới")
    password: str = Field(min_length=8, max_length=100)
    full_name: str | None = Field(default=None, max_length=100)
    email: str | None = Field(default=None, max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class UserAccountOut(BaseModel):
    user_id: int
    username: str
    full_name: str | None
    email: str | None
    role: Literal["admin", "viewer"]
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None


class UserListOut(BaseModel):
    total: int
    data: list[UserAccountOut]
    env_accounts: list[UserOut] = Field(description="Hai tài khoản cấu hình trong .env (không sửa được trên web)")


class UserPatchIn(BaseModel):
    role: Literal["admin", "viewer"] | None = None
    is_active: bool | None = None


class PasswordResetIn(BaseModel):
    password: str = Field(min_length=8, max_length=100)


def _out(record: user_store.UserRecord) -> UserAccountOut:
    return UserAccountOut(
        user_id=record.user_id,
        username=record.username,
        full_name=record.full_name,
        email=record.email,
        role=record.role,  # type: ignore[arg-type]
        is_active=record.is_active,
        created_at=record.created_at,
        last_login_at=record.last_login_at,
    )


def _unavailable(exc: Exception) -> HTTPException:
    return HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))


def _password_strong(password: str) -> bool:
    return any(c.isalpha() for c in password) and any(c.isdigit() for c in password)


@router.post("/api/v1/auth/register", response_model=UserAccountOut, status_code=201,
             summary="Đăng ký tài khoản mới (vai trò Người xem)")
def register(payload: RegisterIn) -> UserAccountOut:
    if os.getenv("AUTH_ALLOW_REGISTER", "true").strip().lower() in {"0", "false", "no"}:
        raise HTTPException(status_code=403, detail="Hệ thống đang tắt chức năng đăng ký")
    if not _password_strong(payload.password):
        raise HTTPException(status_code=422, detail="Mật khẩu cần ít nhất 8 ký tự, có cả chữ và số")
    try:
        record = user_store.create_user(
            payload.username, hash_password(payload.password), full_name=payload.full_name, email=payload.email
        )
    except user_store.UserExists:
        raise HTTPException(status_code=409, detail="Tên đăng nhập đã được sử dụng")
    except user_store.UserStoreUnavailable as exc:
        raise _unavailable(exc)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return _out(record)


@router.get("/api/v1/users", response_model=UserListOut, summary="Danh sách tài khoản (Admin)")
def list_users(_admin: UserOut = Depends(require_admin)) -> UserListOut:
    try:
        records = user_store.list_users()
    except user_store.UserStoreUnavailable as exc:
        raise _unavailable(exc)
    env_accounts = []
    for key, role in (("AUTH_ADMIN_USER", "admin"), ("AUTH_VIEWER_USER", "viewer")):
        name = os.getenv(key, "").strip()
        if name:
            env_accounts.append(UserOut(username=name, role=role))
    return UserListOut(total=len(records), data=[_out(r) for r in records], env_accounts=env_accounts)


@router.patch("/api/v1/users/{user_id}", response_model=UserAccountOut, summary="Đổi vai trò hoặc khóa tài khoản (Admin)")
def patch_user(user_id: int, payload: UserPatchIn, admin: UserOut = Depends(require_admin)) -> UserAccountOut:
    if payload.role is None and payload.is_active is None:
        raise HTTPException(status_code=422, detail="Cần ít nhất một trường role hoặc is_active")
    try:
        current = next((r for r in user_store.list_users() if r.user_id == user_id), None)
        if current is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản")
        if current.username == admin.username and (payload.is_active is False or payload.role == "viewer"):
            raise HTTPException(status_code=409, detail="Không tự khóa hoặc tự hạ quyền tài khoản đang đăng nhập")
        record = user_store.update_user(user_id, role=payload.role, is_active=payload.is_active)
    except user_store.UserStoreUnavailable as exc:
        raise _unavailable(exc)
    if record is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản")
    return _out(record)


@router.post("/api/v1/users/{user_id}/password", status_code=204, summary="Đặt lại mật khẩu (Admin)")
def reset_password(user_id: int, payload: PasswordResetIn, _admin: UserOut = Depends(require_admin)) -> None:
    if not _password_strong(payload.password):
        raise HTTPException(status_code=422, detail="Mật khẩu cần ít nhất 8 ký tự, có cả chữ và số")
    try:
        ok = user_store.set_password(user_id, hash_password(payload.password))
    except user_store.UserStoreUnavailable as exc:
        raise _unavailable(exc)
    if not ok:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản")
