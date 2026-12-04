"""Kiểm thử API không gọi mô hình ngôn ngữ thật: máy có khóa LLM trong môi trường thì chatbot vẫn chạy tầng 1,
trừ các bài tự đặt LLM giả."""

import os

os.environ["CHAT_AGENT"] = "off"
