FROM python:3.11-slim

# 必要なシステムパッケージ
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    libgl1-mesa-glx \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# ndlocr-lite をクローン
RUN git clone --depth 1 https://github.com/ndl-lab/ndlocr-lite.git

# ndlocr-lite の依存パッケージをインストール
RUN pip install --no-cache-dir -r ndlocr-lite/requirements.txt

# API の依存パッケージをインストール
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# アプリケーションコードをコピー
COPY main.py .

# Renderは PORT 環境変数を設定する
ENV PORT=8000

CMD ["python3", "main.py"]
