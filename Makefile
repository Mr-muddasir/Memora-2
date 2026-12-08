.PHONY: backend-check backend-test mobile-check mobile-test svgs demo up down

backend-check:
	cd backend && uv run ruff check app tests && uv run ruff format --check app tests && uv run mypy app tests && uv run lint-imports

backend-test:
	cd backend && uv run pytest -m "not integration and not e2e and not eval" --cov=app --cov-fail-under=85

mobile-check:
	cd mobile && flutter analyze

mobile-test:
	cd mobile && flutter test

svgs:
	python tools/build_svg_assets.py

demo:
	cd backend && uv run python scripts/run_demo.py

up:
	docker compose up --build

down:
	docker compose down
