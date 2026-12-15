FROM node:24-bookworm-slim AS web
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY ToolTrial.html /build/
COPY data/ /build/data/
COPY evidence/ /build/evidence/
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt && useradd --create-home --uid 10001 tooltrial
COPY tooltrial/ tooltrial/
COPY data/ data/
COPY evidence/ evidence/
COPY examples/ examples/
COPY ToolTrial.html ./
COPY --from=web /build/frontend/dist/ frontend/dist/
RUN python -m pip check
ENV TOOLTRIAL_HISTORY=/home/tooltrial/runs.sqlite3
USER tooltrial
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=10s --start-period=40s --retries=6 CMD ["python","-c","import urllib.request as u; [u.urlopen('http://127.0.0.1:8000'+path, timeout=7).close() for path in ('/runs?limit=1','/app/')]"]
CMD ["python","-m","uvicorn","tooltrial.service:app","--host","0.0.0.0","--port","8000"]
