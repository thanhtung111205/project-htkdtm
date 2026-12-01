# Ảnh Docker cho website EduVision BI (nhóm 03): build React bằng Vite, phục vụ bằng nginx.
# Đề cương mục 13: toàn bộ hệ thống chạy được bằng Docker Compose (G14).

# ---------- bước 1: build ----------
FROM node:22-alpine AS build
WORKDIR /app

# Cài thư viện trước để tận dụng cache khi chỉ sửa mã.
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY . .
# Vite gắn biến VITE_* vào mã lúc build, nên truyền qua build arg (xem docker-compose.yml, dịch vụ web).
# Đây là địa chỉ TRÌNH DUYỆT gọi tới, nên dùng localhost chứ không dùng tên dịch vụ Docker.
ARG VITE_API_BASE_URL=http://localhost:8000/api/v1
ARG VITE_SUPERSET_DASHBOARD_URL=http://localhost:8088
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL \
    VITE_SUPERSET_DASHBOARD_URL=$VITE_SUPERSET_DASHBOARD_URL
RUN npm run build

# ---------- bước 2: phục vụ tĩnh ----------
FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=10s --timeout=3s --retries=5 CMD wget -qO- http://127.0.0.1/ >/dev/null || exit 1
