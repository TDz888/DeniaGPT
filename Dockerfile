# Sử dụng Python bản slim cho nhẹ
FROM python:3.11-slim

# Cài đặt múi giờ và các gói hệ thống cần thiết
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Asia/Ho_Chi_Minh

RUN apt-get update && apt-get install -y --no-install-recommends \
    tzdata \
    gcc \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy và cài đặt dependencies trước để tận dụng cache của Docker
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy toàn bộ source code
COPY . .

# Lệnh chạy bot
CMD ["python3", "run.py"]
