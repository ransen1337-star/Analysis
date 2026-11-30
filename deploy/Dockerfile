FROM node:22-bookworm-slim AS frontend
WORKDIR /build
COPY webui/package*.json webui/
RUN npm ci --prefix webui
COPY webui webui
COPY main/assets/branding main/assets/branding
RUN npm run build --prefix webui

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    CORTEX_STATE_DIR=/data CORTEX_HOST=0.0.0.0 CORTEX_ACCESS_MODE=lan \
    CORTEX_DEPLOYMENT_MODE=container CORTEX_UPDATES_ENABLED=0 \
    CORTEX_RENDER_DEVICE=cpu
RUN apt-get update && apt-get install -y --no-install-recommends libcairo2 fontconfig fonts-noto-cjk chromium \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 cortex && useradd --uid 10001 --gid cortex --create-home cortex
WORKDIR /app
COPY main/requirements.lock /app/main/requirements.lock
RUN pip install --no-cache-dir -r main/requirements.lock
COPY main /app/main
COPY webui/backend /app/webui/backend
COPY webui/__init__.py /app/webui/__init__.py
COPY --from=frontend /build/webui/dist /app/webui/dist
COPY start.py README.md LICENSE NOTICE TRADEMARKS.md /app/
COPY docs /app/docs
RUN mkdir /data && chown cortex:cortex /data
USER cortex
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"
CMD ["python", "start.py"]
