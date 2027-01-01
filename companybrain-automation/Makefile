.PHONY: up seed eval eval-fast lint logs down reset

up:
	docker compose up -d --build

seed:
	docker compose exec api python -m app.ingest --seed --source fixture

eval:
	docker compose exec api python -m eval.run_eval --delay 0.5 --write-report /tmp/eval-report.md
	docker cp companybrain-automation:/tmp/eval-report.md ../docs/eval-report.md

eval-fast:
	docker compose exec api python -m eval.run_eval --retrieval-only

lint:
	ruff check app dashboard eval
	ruff format --check app dashboard eval

logs:
	docker compose logs -f

down:
	docker compose down

reset:
	docker compose down -v
