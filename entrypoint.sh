#!/bin/bash
set -e

case "$SERVICE_TYPE" in
  api)
    alembic upgrade head
    exec uvicorn src.main:app --host 0.0.0.0 --port 8000
    ;;
  worker)
    exec celery -A src.tickets.celery_config.celery_app worker --loglevel=info --concurrency=2 -Q classification,processing
    ;;
  beat)
    exec celery -A src.tickets.celery_config.celery_app beat --loglevel=info
    ;;
  *)
    exec "$@"
    ;;
esac
