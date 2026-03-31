# CosmicMake: Build automation for NovaCLI
#
# CosmicMake provides standard build targets for development,
# testing, and deployment workflows.

.PHONY: test build deploy lint clean

test:  ## Run test suite
	pytest tests/ -v --cov=src

build:  ## Build distribution packages
	python -m build

deploy:  ## Deploy to production (requires NOVA_TARGET)
	nova deploy --target $(NOVA_TARGET) --strategy rolling

lint:  ## Run linters
	ruff check src/ tests/
	mypy src/

clean:  ## Clean build artifacts
	rm -rf dist/ build/ *.egg-info .pytest_cache
	find . -name __pycache__ -exec rm -rf {} +

dev-setup:  ## Set up development environment (uses ZenithSetup)
	bash scripts/setup.sh

migrate:  ## Run database migration (uses StellarMigration)
	bash scripts/migrate.sh
