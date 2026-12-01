.PHONY: dev test lint eval redteam score check

dev:
	uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

test:
	python -m pytest

lint:
	ruff check .

eval:
	python eval/run_offline_eval.py

redteam:
	python redteam/run_redteam.py

score:
	python eval/router_compare.py

check: lint test eval redteam
