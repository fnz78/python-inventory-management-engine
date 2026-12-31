# Python Inventory Management Engine

A modular, object-oriented Python inventory management system built with zero third-party runtime dependencies. It demonstrates encapsulation, inheritance (including multi-level), polymorphism, abstract base classes, a custom exception hierarchy, JSON and CSV persistence with atomic writes, an interactive CLI, automated `pytest` testing with a minimum 80% coverage gate, and GitHub Actions CI.

## Features

- **Product management:** Add, view, list/search/filter, update (atomically), and delete products.
- **Stock management:** Add and remove stock with strict positive-integer validation, non-negative invariants, low-stock alerts, and expiry guards for perishable items.
- **OOP architecture:**
  - Abstract base classes: `Product` and `ProductRepository` (`abc.ABC`), plus `FileProductRepository` (Template Method pattern).
  - Concrete hierarchy: `PhysicalProduct` → `Product`, `PerishableProduct` → `PhysicalProduct` (multi-level), `DigitalProduct` → `Product`.
  - Encapsulation: private fields, read-only `sku` and `quantity`, validating property setters, defensive cloning, and atomic `update_details()`.
  - Polymorphism: overridden `calculate_handling_cost()`, `calculate_inventory_value()`, `remove_stock()`, `get_extra_attributes()`, and `get_summary()`.
- **Custom exception hierarchy:** Rooted at `InventoryError` with `InvalidProductError`, `ProductNotFoundError`, `InsufficientStockError`, `DuplicateProductError`, and `PersistenceError` (`JSONStorageError`, `CSVStorageError`).
- **Persistence:** Registry-based `ProductSerializer` shared by `JsonProductRepository` (versioned JSON envelope) and `CsvProductRepository` (canonical single-table header), with exact `Decimal` strings, ISO-8601 dates/UTC timestamps, UTF-8 encoding, and atomic temp-file swaps.
- **Interactive CLI:** Menu-driven terminal interface cleanly separated from business logic, with cross-format JSON ↔ CSV export/import and friendly error reporting.
- **Testing & CI:** `pytest` + `pytest-cov` enforcing **≥ 80%** branch coverage via `pyproject.toml` and GitHub Actions.

## Project Structure

```text
python-inventory-management-engine/
├── .github/workflows/ci.yml
├── src/inventory_engine/
│   ├── __main__.py
│   ├── exceptions.py
│   ├── models/
│   │   ├── base.py
│   │   ├── physical.py
│   │   ├── perishable.py
│   │   └── digital.py
│   ├── repositories/
│   │   ├── base.py
│   │   ├── serializers.py
│   │   ├── memory_repo.py
│   │   ├── file_repo.py
│   │   ├── json_repo.py
│   │   └── csv_repo.py
│   ├── services/
│   │   └── inventory_service.py
│   └── cli/
│       ├── formatter.py
│       └── app.py
├── tests/
│   ├── conftest.py
│   ├── unit/
│   └── integration/
└── pyproject.toml
```

## Getting Started

Requires **Python 3.11+**.

```bash
# Install in editable mode with test dependencies
python -m pip install -e ".[dev]"

# Run the interactive CLI (defaults to data/inventory.json)
python -m inventory_engine

# Or choose CSV persistence and a custom file path
python -m inventory_engine --format csv --file data/inventory.csv
```

## Running Tests & Coverage

```bash
# Runs pytest with branch coverage and enforces >= 80% coverage
pytest
```
