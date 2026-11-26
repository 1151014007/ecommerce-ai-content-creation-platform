FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_LINK_MODE=copy
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-noto-cjk curl libgomp1 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv==0.12.5
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY app ./app
COPY migrations ./migrations
COPY scripts ./scripts
COPY alembic.ini .env.example ./
RUN groupadd -g 10001 creator && useradd -u 10001 -g creator -m creator && mkdir -p /data/media /data/models && chown -R creator:creator /data /app
USER creator
ENV MEDIA_ROOT=/data/media CUTOUT_WEIGHTS_DIR=/data/models CHINESE_FONT_PATH=/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc FFMPEG_BIN=ffmpeg FFPROBE_BIN=ffprobe
EXPOSE 18003
CMD ["uv", "run", "--no-dev", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "18003"]
