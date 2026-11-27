FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_LINK_MODE=copy
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    rm -f /etc/apt/apt.conf.d/docker-clean \
    && sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
    && apt-get -o Acquire::Retries=3 update \
    && apt-get -o Acquire::Retries=3 install -y --no-install-recommends ffmpeg fonts-noto-cjk curl libgomp1
RUN pip install --no-cache-dir uv==0.12.5
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    UV_HTTP_TIMEOUT=60 uv sync --frozen --no-dev
COPY app ./app
COPY migrations ./migrations
COPY scripts ./scripts
COPY examples ./examples
COPY alembic.ini .env.example ./
RUN groupadd -g 10001 creator && useradd -u 10001 -g creator -m creator && mkdir -p /data/media /data/models && chown -R creator:creator /data /app
USER creator
ENV MEDIA_ROOT=/data/media CUTOUT_WEIGHTS_DIR=/data/models CHINESE_FONT_PATH=/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc FFMPEG_BIN=ffmpeg FFPROBE_BIN=ffprobe
EXPOSE 18003
CMD ["uv", "run", "--no-dev", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "18003"]
