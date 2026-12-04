"""Tự nhập dashboard từ tệp YAML của kho khi Superset khởi động, để máy dựng mới có ngay đủ dashboard.

Vì sao không dùng `superset import-dashboards`: tệp xuất che mật khẩu CSDL nên lệnh đó báo lỗi kiểm tra, và nó chỉ ghi
đè dashboard, giữ nguyên biểu đồ và dataset đã có. Ở đây dùng ImportAssetsCommand (ghi đè toàn bộ) và truyền mật khẩu từ
SUPERSET_DB_PASSWORD.

Chỉ nhập khi gói trong kho khác lần nhập trước hoặc thiếu dashboard. Trước khi ghi đè, bản đang có được xuất ra
superset_home/backups. Đang sửa dashboard trên máy và chưa muốn bị ghi đè thì tạo tệp đánh dấu:
    docker exec eduvision-superset touch /app/superset_home/KHONG_NHAP_DASHBOARD
Ép nhập lại: đặt SUPERSET_IMPORT_DASHBOARDS=force (tắt hẳn: off).
"""

from __future__ import annotations

import hashlib
import io
import os
import re
import sys
import zipfile
from datetime import datetime
from pathlib import Path

BUNDLE_DIR = Path(os.environ.get("DASHBOARD_BUNDLE_DIR", "/app/dashboards"))
HOME = Path(os.environ.get("SUPERSET_HOME", "/app/superset_home"))
HASH_FILE = HOME / "dashboard_bundle.sha256"
SKIP_FILE = HOME / "KHONG_NHAP_DASHBOARD"


def read_bundle(folder: Path) -> dict[str, str]:
    """{đường dẫn tương đối: nội dung} của mọi tệp YAML. Đổi loại gói thành 'assets' để nhập ghi đè toàn bộ."""
    contents = {p.relative_to(folder).as_posix(): p.read_text(encoding="utf-8").replace("\r\n", "\n")
                for p in sorted(folder.rglob("*.yaml"))}
    if "metadata.yaml" in contents:
        contents["metadata.yaml"] = re.sub(r"(?m)^type:.*$", "type: assets", contents["metadata.yaml"])
    return contents


def bundle_hash(contents: dict[str, str]) -> str:
    digest = hashlib.sha256()
    for name in sorted(contents):
        if name == "metadata.yaml":                      # chỉ chứa thời điểm xuất, không phải nội dung dashboard
            continue
        digest.update(name.encode("utf-8") + b"\0" + contents[name].encode("utf-8") + b"\0")
    return digest.hexdigest()


def bundle_slugs(contents: dict[str, str]) -> set[str]:
    slugs = set()
    for name, text in contents.items():
        if name.startswith("dashboards/"):
            found = re.search(r"(?m)^slug:\s*['\"]?([\w-]+)", text)
            if found:
                slugs.add(found.group(1))
    return slugs


def decide(mode: str, skip: bool, stored: str | None, current: str, wanted: set[str], existing: set[str]) -> tuple[bool, str]:
    """(có nhập không, lý do)."""
    if mode == "off":
        return False, "SUPERSET_IMPORT_DASHBOARDS=off"
    if mode == "force":
        return True, "được yêu cầu nhập lại"
    missing = wanted - existing
    if skip:
        return False, "có tệp đánh dấu KHONG_NHAP_DASHBOARD" + (f" (đang thiếu: {', '.join(sorted(missing))})" if missing else "")
    if missing:
        return True, f"thiếu dashboard: {', '.join(sorted(missing))}"
    if stored != current:
        return True, "tệp dashboard trong kho đã thay đổi"
    return False, "dashboard đã đúng bản trong kho"


def main() -> int:
    if not BUNDLE_DIR.is_dir():
        print(f"[dashboard] không có thư mục {BUNDLE_DIR}, bỏ qua")
        return 0
    contents = read_bundle(BUNDLE_DIR)
    wanted = bundle_slugs(contents)
    current = bundle_hash(contents)

    from superset.app import create_app

    app = create_app()
    with app.app_context(), app.test_request_context():
        from flask import g
        from superset import db, security_manager
        from superset.commands.dashboard.export import ExportDashboardsCommand
        from superset.commands.importers.v1.assets import ImportAssetsCommand
        from superset.models.dashboard import Dashboard

        g.user = security_manager.find_user(username=os.environ.get("SUPERSET_ADMIN_USER") or "admin")
        rows = db.session.query(Dashboard.id, Dashboard.slug).all()
        existing = {slug for _, slug in rows if slug}
        stored = HASH_FILE.read_text(encoding="utf-8").strip() if HASH_FILE.is_file() else None
        go, reason = decide(os.environ.get("SUPERSET_IMPORT_DASHBOARDS", "auto").strip().lower(),
                            SKIP_FILE.exists(), stored, current, wanted, existing)
        print(f"[dashboard] {'nhập' if go else 'không nhập'}: {reason}")
        if not go:
            return 0

        ids = [i for i, slug in rows if slug in wanted]
        if ids:
            backup = HOME / "backups" / f"dashboards_{datetime.now():%Y%m%d_%H%M%S}.zip"
            backup.parent.mkdir(parents=True, exist_ok=True)
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w") as archive:
                for name, content in ExportDashboardsCommand(ids).run():
                    # Superset 4.1 trả nội dung là hàm tạo chuỗi; bản cũ trả thẳng chuỗi.
                    archive.writestr(f"dashboard_export/{name}", content() if callable(content) else content)
            backup.write_bytes(buffer.getvalue())
            print(f"[dashboard] đã sao lưu bản đang có vào {backup}")

        password = os.environ["SUPERSET_DB_PASSWORD"]
        passwords = {name: password for name in contents if name.startswith("databases/")}
        ImportAssetsCommand(dict(contents), passwords=passwords).run()
        HASH_FILE.write_text(current, encoding="utf-8")
        print(f"[dashboard] đã nhập {len(wanted)} dashboard: {', '.join(sorted(wanted))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
