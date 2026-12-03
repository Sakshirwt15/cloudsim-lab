# Build context is the repo root (see docker-compose.yml) so we can include ./common
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app:/app/common

WORKDIR /app

COPY worker/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY common/ /app/common/
COPY worker/cloudsim_worker /app/cloudsim_worker

RUN useradd --create-home appuser
USER appuser

CMD ["python", "-m", "cloudsim_worker.runner"]
