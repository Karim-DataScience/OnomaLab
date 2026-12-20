.PHONY: install lint fmt test check
install:
	python -m pip install -e ".[dev]"
lint:
	ruff check .
fmt:
	ruff format .
test:
	pytest
check: lint test
