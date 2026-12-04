# PMU Tracker v2 — une seule image pour le site (web) et le collecteur.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    TZ=Europe/Paris \
    PMU_DATA_DIR=/data

RUN apt-get update \
 && apt-get install -y --no-install-recommends tzdata \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 1000 pmu \
 && mkdir -p /data && chown pmu:pmu /data

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY pmutracker ./pmutracker
COPY web ./web

USER pmu
VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=60s --timeout=10s --start-period=30s --retries=3 \
  CMD python -m pmutracker.healthcheck web

CMD ["uvicorn", "web.server:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
