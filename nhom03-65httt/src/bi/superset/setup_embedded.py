"""Chuẩn bị nhúng dashboard bằng guest token (HA5): vai trò khách và cấu hình nhúng cho 6 dashboard.

Chạy trong container Superset sau `superset init` (docker-init.sh gọi tự động). Chạy lại an toàn.
  1. Tạo vai trò EmbedViewer = quyền của Gamma + quyền đọc mọi dataset của CSDL dw (khớp GUEST_ROLE_NAME).
     Gamma mặc định không có quyền dataset nên nếu dùng thẳng Gamma, dashboard nhúng sẽ báo thiếu quyền.
  2. Bật "Embed dashboard" cho 6 dashboard theo slug, chỉ cho phép các origin trong SUPERSET_FRAME_ANCESTORS.
In ra slug -> uuid nhúng; API backend tự tra uuid này qua REST nên không cần chép tay.
"""

from __future__ import annotations

import os

ROLE_NAME = "EmbedViewer"
SLUGS = (
    "tong-quan-bhi",
    "so-sanh-nen-tang",
    "phan-tich-khia-canh",
    "su-kien-bien-dong",
    "du-bao-khuyen-nghi",
    "suc-khoe-pipeline",
)


def allowed_domains() -> list[str]:
    raw = os.environ.get("SUPERSET_FRAME_ANCESTORS", "http://localhost:3000,http://127.0.0.1:3000")
    return [item.strip() for item in raw.split(",") if item.strip()]


def main() -> int:
    from superset.app import create_app

    app = create_app()
    with app.app_context():
        from superset import db, security_manager
        from superset.daos.dashboard import EmbeddedDashboardDAO
        from superset.models.dashboard import Dashboard

        gamma = security_manager.find_role("Gamma")
        role = security_manager.find_role(ROLE_NAME) or security_manager.add_role(ROLE_NAME)
        wanted = set(gamma.permissions if gamma else [])
        access = security_manager.find_permission_view_menu("all_datasource_access", "all_datasource_access")
        if access is not None:
            wanted.add(access)
        added = [perm for perm in wanted if perm not in role.permissions]
        role.permissions.extend(added)
        db.session.commit()
        print(f"[embed] vai trò {ROLE_NAME}: {len(role.permissions)} quyền (thêm {len(added)})")

        domains = allowed_domains()
        for slug in SLUGS:
            dashboard = db.session.query(Dashboard).filter_by(slug=slug).one_or_none()
            if dashboard is None:
                print(f"[embed] bỏ qua {slug}: chưa nhập dashboard này (xem dashboards/README.md)")
                continue
            embedded = EmbeddedDashboardDAO.upsert(dashboard, domains)
            db.session.commit()
            print(f"[embed] {slug} -> {embedded.uuid}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
