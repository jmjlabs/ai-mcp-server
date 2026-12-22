.PHONY: all build test lint demo build-pages clean

all: lint test build

build:
	uv sync

test:
	uv run pytest -v

lint:
	uvx ruff check .
	uvx ruff format --check .

demo:
	uv run ai-mcp-server --demo

build-pages:
	@rm -rf dist && mkdir -p dist
	cp -R web/* dist/
	python3 scripts/bundle_pyodide.py
	touch dist/.nojekyll

clean:
	rm -rf dist/ build/ .pytest_cache/ .ruff_cache/
