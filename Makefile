.PHONY: install run test smoke lint audit lock docker

install:
	python -m pip install -r requirements-dev.txt

run:
	streamlit run app.py

test:
	python -m pytest -q

smoke:
	python tests/ui_smoke.py

lint:
	ruff check .

audit:
	bandit -q -r volatilitylab views app.py
	pip-audit -r requirements.txt

lock:
	pip-compile --generate-hashes --strip-extras -o requirements.lock requirements.txt

docker:
	docker build -t volatilitylab . && docker run --rm -p 8501:8501 --env-file .env volatilitylab
