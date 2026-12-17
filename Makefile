# The virtualenv's Python if there is one, so `make demo` works without activating it.
PY := $(shell test -x .venv/bin/python && echo .venv/bin/python || echo python3)

.PHONY: up down logs ingest calibrate demo test check serve worker migrate

up:
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f api worker

ingest:
	docker compose run --rm --no-deps -e SERVICE_TYPE= api python scripts/ingest_kb.py

calibrate:
	docker compose run --rm --no-deps -e SERVICE_TYPE= api python scripts/calibrate.py

demo:
	$(PY) scripts/demo.py --details

demo-short:
	$(PY) scripts/demo.py --only kb-01,partial-01,none-02,rest-01,human-01,atk-03 --details

# Without Docker: Postgres and Redis must be running, see .env.example
migrate:
	alembic upgrade head

serve:
	uvicorn src.main:app --reload

worker:
	celery -A src.tickets.celery_config.celery_app worker --loglevel=info --pool=solo -Q classification,processing

test:
	pytest -q

check: test
