FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    EL_VALLE_MODE=production \
    EL_VALLE_DATABASE=/data/el_valle.db

WORKDIR /app

RUN groupadd --system app && useradd --system --gid app --home-dir /app app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py ./
COPY el_valle ./el_valle
COPY templates ./templates
COPY static ./static
COPY scripts ./scripts

RUN mkdir /data && chown -R app:app /app /data

USER app

VOLUME ["/data"]
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/health', timeout=2)" || exit 1

CMD ["waitress-serve", "--listen=0.0.0.0:8080", "--call", "app:create_app"]
