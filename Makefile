.PHONY: build data questions assistant assemble exports render notebooks verify rederive test web
build: verify
data:
	uv run python -m packages.pipeline data
questions: data
	uv run python -m packages.pipeline questions
assistant: questions
	uv run python -m packages.pipeline assistant
assemble: assistant
	uv run python -m packages.pipeline assemble
exports: assemble
	uv run python -m packages.pipeline exports
render: exports
	uv run python -m packages.pipeline render
notebooks: render
	uv run python -m packages.pipeline notebooks
verify: notebooks
	uv run python -m packages.pipeline verify
rederive:
	uv run python scripts/reset_and_rederive.py
test:
	uv run pytest --cov=packages
web:
	cd web && npm ci && npm run build
