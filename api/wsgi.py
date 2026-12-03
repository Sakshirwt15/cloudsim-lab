"""Gunicorn entrypoint: `gunicorn wsgi:app`."""
import logging

from cloudsim_api import create_app
from cloudsim_common.config import Settings
from cloudsim_common.storage import JobStore

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

settings = Settings.from_env()

if settings.auto_create_resources:
    # Dev convenience: create the DynamoDB table and S3 bucket if missing.
    JobStore(settings).ensure_resources()

app = create_app(settings=settings)
