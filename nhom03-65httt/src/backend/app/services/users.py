"""Tài khoản đăng ký trên website (bảng app.user_account, migration 0008).

Hai tài khoản trong .env (AUTH_ADMIN_*, AUTH_VIEWER_*) vẫn được kiểm tra trước, nên hệ thống chạy được cả khi
CSDL chưa có migration 0008. Mọi hàm ở đây trả None hoặc ném UserStoreUnavailable thay vì để lộ lỗi CSDL.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import os
import re

import psycopg

from app.core.config import get_settings

USERNAME_RE = re.compile(r"^[a-z0-9_.]{3,40}$")
ROLES = ("admin", "viewer")


class UserStoreUnavailable(RuntimeError):
    """CSDL chưa cấu hình, không kết nối được hoặc chưa chạy migration 0008."""


class UserExists(ValueError):
    """Tên đăng nhập đã tồn tại (kể cả trùng với tài khoản cấu hình trong .env)."""


@dataclass
class UserRecord:
    user_id: int
    username: str
    full_name: str | None
    email: str | None
    password_hash: str
    role: str
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None


_COLUMNS = "user_id, username, full_name, email, password_hash, role, is_active, created_at, last_login_at"


def _connect() -> psycopg.Connection:
    url = get_settings().database_url
    if not url:
        raise UserStoreUnavailable("Chưa cấu hình cơ sở dữ liệu")
    try:
        conn = psycopg.connect(url, connect_timeout=3)
    except psycopg.Error as exc:
        raise UserStoreUnavailable(f"Không kết nối được CSDL ({type(exc).__name__})") from exc
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass('app.user_account') IS NOT NULL")
        if not cur.fetchone()[0]:
            conn.close()
            raise UserStoreUnavailable("CSDL chưa chạy migration 0008 (bảng app.user_account)")
    return conn


def normalize_username(username: str) -> str:
    return username.strip().lower()


def reserved_usernames() -> set[str]:
    """Tên của hai tài khoản cấu hình trong .env: không cho đăng ký trùng để tránh chiếm quyền."""
    names = {os.getenv("AUTH_ADMIN_USER", ""), os.getenv("AUTH_VIEWER_USER", "")}
    return {normalize_username(name) for name in names if name.strip()}


def get_by_username(username: str) -> UserRecord | None:
    try:
        conn = _connect()
    except UserStoreUnavailable:
        return None
    with conn:
        row = conn.execute(
            f"SELECT {_COLUMNS} FROM app.user_account WHERE lower(username) = %s",
            (normalize_username(username),),
        ).fetchone()
    return UserRecord(*row) if row else None


def touch_last_login(user_id: int) -> None:
    try:
        conn = _connect()
    except UserStoreUnavailable:
        return
    with conn:
        conn.execute("UPDATE app.user_account SET last_login_at = now() WHERE user_id = %s", (user_id,))


def create_user(
    username: str,
    password_hash: str,
    *,
    full_name: str | None = None,
    email: str | None = None,
    role: str = "viewer",
) -> UserRecord:
    name = normalize_username(username)
    if not USERNAME_RE.fullmatch(name):
        raise ValueError("Tên đăng nhập 3 đến 40 ký tự, chỉ gồm chữ thường không dấu, số, dấu chấm, gạch dưới")
    if role not in ROLES:
        raise ValueError("Vai trò không hợp lệ")
    if name in reserved_usernames():
        raise UserExists(name)
    conn = _connect()
    with conn:
        try:
            row = conn.execute(
                f"INSERT INTO app.user_account (username, full_name, email, password_hash, role) "
                f"VALUES (%s, %s, %s, %s, %s) RETURNING {_COLUMNS}",
                (name, full_name or None, email or None, password_hash, role),
            ).fetchone()
        except psycopg.errors.UniqueViolation as exc:
            raise UserExists(name) from exc
    return UserRecord(*row)


def list_users() -> list[UserRecord]:
    conn = _connect()
    with conn:
        rows = conn.execute(f"SELECT {_COLUMNS} FROM app.user_account ORDER BY created_at DESC").fetchall()
    return [UserRecord(*row) for row in rows]


def update_user(user_id: int, *, role: str | None = None, is_active: bool | None = None) -> UserRecord | None:
    if role is not None and role not in ROLES:
        raise ValueError("Vai trò không hợp lệ")
    conn = _connect()
    with conn:
        row = conn.execute(
            f"UPDATE app.user_account SET role = coalesce(%s, role), is_active = coalesce(%s, is_active) "
            f"WHERE user_id = %s RETURNING {_COLUMNS}",
            (role, is_active, user_id),
        ).fetchone()
    return UserRecord(*row) if row else None


def set_password(user_id: int, password_hash: str) -> bool:
    conn = _connect()
    with conn:
        cur = conn.execute("UPDATE app.user_account SET password_hash = %s WHERE user_id = %s", (password_hash, user_id))
        return cur.rowcount == 1
