# Python Inventory Management Engine

[![CI](https://github.com/fnz78/python-inventory-management-engine/actions/workflows/ci.yml/badge.svg)](https://github.com/fnz78/python-inventory-management-engine/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)
![Coverage 99.18%](https://img.shields.io/badge/coverage-99.18%25-brightgreen.svg)
![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)

An object-oriented inventory management system built using Python. Zero third-party runtime dependencies, clean layered architecture, JSON and CSV persistence with atomic writes, a custom exception hierarchy, an interactive CLI, and automated testing with GitHub Actions CI.

## Features

- **Product management:** Add, view, search (by name or SKU), update (atomically), and delete products.
- **Stock management:** Add and remove stock with strict positive-integer validation, non-negative stock invariants, low-stock warnings, and expiry protection for perishable goods.
- **Object-oriented architecture:** Abstract base classes, single- and multi-level inheritance, validated encapsulation, and polymorphic behavior across product types and storage backends.
- **Custom exception handling:** Explicit domain and persistence exception hierarchy with contextual attributes and chained root causes (`from exc`).
- **JSON persistence:** Versioned JSON envelope preserving concrete product types, exact `Decimal` strings, and UTC ISO-8601 timestamps.
- **CSV persistence:** Canonical 13-column single-table CSV format handling Unicode, quoted newlines/commas, and missing/malformed data safely.
- **Automated unit & integration testing:** `pytest` + `pytest-cov` suite enforcing a minimum **80%** branch coverage gate (currently **99.18%**).

## Technology Stack

- **Python 3.11+** (standard library only at runtime: `abc`, `argparse`, `csv`, `datetime`, `decimal`, `json`, `pathlib`, `re`, `urllib.parse`)
- **pytest** — unit and integration testing
- **pytest-cov** — branch coverage reporting and enforcement
- **Ruff** — linting and code formatting
- **GitHub Actions** — automated multi-version / cross-OS CI

## Architecture

The engine follows a **4-layer architecture** using Python's `src/` layout so domain logic stays decoupled from storage and terminal I/O:

```mermaid
flowchart TD
    Main["__main__.py (Composition Root)"] --> CLI["CLI Layer (InventoryCLI, formatter.py)"]
    CLI --> Service["Service Layer (InventoryService)"]
    Service --> RepoABC["ProductRepository / BaseRepository (ABC)"]
    Service --> Models["Domain Models (Product hierarchy)"]
    RepoImpl["JSON / CSV / InMemory Repositories"] --> RepoABC
    RepoImpl --> Serializer["ProductSerializer (Type Registry)"]
    Serializer --> Models
    Models --> Exceptions["Custom Exceptions (InventoryError hierarchy)"]
    RepoImpl --> Exceptions
    Service --> Exceptions
    CLI --> Exceptions
```

### Layer Responsibilities

| Layer | Module(s) | Responsibility |
| --- | --- | --- |
| **Domain** | `models/` | `Product` (ABC) and concrete subclasses with invariants, validation, and polymorphic methods. |
| **Exceptions** | `exceptions.py` | Domain and storage exception hierarchy rooted at `InventoryError`. |
| **Persistence** | `repositories/` | `BaseRepository` (`save`/`load`), `ProductRepository` (CRUD), `FileProductRepository` (Template Method + atomic writes), `ProductSerializer`, JSON, CSV, and In-Memory implementations. |
| **Application** | `services/` | `InventoryService` orchestrating CRUD, stock changes, search, alerts, valuation, and cross-format transfer via dependency injection. |
| **Presentation** | `cli/`, `__main__.py` | Interactive menu loop, input validation, pure formatting helpers, and startup wiring. |

### Class Hierarchy

```text
Product (ABC)
├── PhysicalProduct          # weight_kg, weight-based handling cost
│   └── PerishableProduct    # expiry_date, cold-chain surcharge, expiry guards
└── DigitalProduct           # download_url, file_size_mb, zero handling cost

BaseRepository (ABC)         # save(products), load()
├── JSONRepository           # versioned JSON file with atomic writes
└── CSVRepository            # canonical CSV file with atomic writes

ProductRepository (ABC)      # add, get, list_all, update, delete, exists
├── InMemoryProductRepository
└── FileProductRepository (ABC)
    ├── JsonProductRepository
    └── CsvProductRepository
```

### Custom Exception Hierarchy

```text
InventoryError
├── InvalidProductError
├── ProductNotFoundError
├── InsufficientStockError
├── DuplicateProductError
└── PersistenceError
    ├── JSONStorageError
    └── CSVStorageError
```

## Installation

Requires **Python 3.11+**.

```bash
git clone https://github.com/fnz78/python-inventory-management-engine.git
cd python-inventory-management-engine

# Recommended: create and activate a virtual environment
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate

# Install in editable mode with dev dependencies
python -m pip install -e ".[dev]"
```

> **Windows quick run without editable install:** set `$env:PYTHONPATH = "src"` before running `python -m inventory_engine`.

## Usage

```bash
# Launch with default JSON storage (data/inventory.json)
python -m inventory_engine

# Launch with CSV storage and a custom file path
python -m inventory_engine --format csv --file data/inventory.csv

# Or invoke the installed console script
inventory-engine --format json --file data/inventory.json
```

### Sample Terminal Output

```text
=====================================
     PYTHON INVENTORY ENGINE
=====================================

1. Add Product
2. View Products
3. Search Product
4. Update Product
5. Delete Product
6. Add Stock
7. Remove Stock
8. Calculate Inventory Value
9. Save Data
10. Exit

Enter your choice: 2
SKU            TYPE        NAME                     CATEGORY            PRICE    QTY        VALUE  STATUS
---------------------------------------------------------------------------------------------------------
DIG-100        digital     Pro Theme                Software           $29.00     50    $1,450.00  OK
PER-100        perishable  Organic Milk             Dairy               $4.50      2        $9.00  LOW
PHY-100        physical    Mechanical Keyboard      Peripherals        $89.99     10      $899.90  OK

Enter your choice: 7
Enter SKU: PER-100
Quantity to remove: 1
[Success] Removed 1 unit(s) from 'PER-100'. New quantity: 1. [WARNING: Low stock]

Enter your choice: 8
=== Inventory Summary ===
Total Products:       3
Low-Stock Alerts:     1
Expired Products:     0
Total Value:          $2,804.35
Total Handling Cost:  $9.75
Total Inventory Value: $2,804.35

Enter your choice: 9
Select storage format (json/csv): csv
File path [data\inventory.csv]: data/inventory.csv
[Success] Saved 3 product(s) to 'data/inventory.csv' (CSV).
```

### Example JSON Data

Prices and weights are stored as strings to preserve exact `Decimal` precision, and `product_type` preserves the concrete class on reload:

```json
{
  "schema_version": "1.0",
  "products": [
    {
      "product_type": "physical",
      "sku": "PHY-100",
      "name": "Mechanical Keyboard",
      "category": "Peripherals",
      "unit_price": "89.99",
      "quantity": 15,
      "reorder_level": 3,
      "created_at": "2026-12-31T15:25:19.194265+00:00",
      "updated_at": "2026-12-31T15:25:19.240930+00:00",
      "weight_kg": "1.20"
    },
    {
      "product_type": "perishable",
      "sku": "PER-100",
      "name": "Organic Milk",
      "category": "Dairy",
      "unit_price": "4.50",
      "quantity": 1,
      "reorder_level": 5,
      "created_at": "2026-12-31T15:25:19.200455+00:00",
      "updated_at": "2026-12-31T15:25:19.248307+00:00",
      "weight_kg": "1.00",
      "expiry_date": "2027-06-01"
    },
    {
      "product_type": "digital",
      "sku": "DIG-100",
      "name": "Pro Theme",
      "category": "Software",
      "unit_price": "29.00",
      "quantity": 50,
      "reorder_level": 10,
      "created_at": "2026-12-31T15:25:19.220354+00:00",
      "updated_at": "2026-12-31T15:25:19.220354+00:00",
      "download_url": "https://example.com/theme.zip",
      "file_size_mb": "12.50"
    }
  ]
}
```

### Example CSV Data

```csv
product_type,sku,name,category,unit_price,quantity,reorder_level,weight_kg,expiry_date,download_url,file_size_mb,created_at,updated_at
digital,DIG-100,Pro Theme,Software,29.00,50,10,,,https://example.com/theme.zip,12.50,2026-12-31T15:25:19.220354+00:00,2026-12-31T15:25:19.220354+00:00
perishable,PER-100,Organic Milk,Dairy,4.50,1,5,1.00,2027-06-01,,,2026-12-31T15:25:19.200455+00:00,2026-12-31T15:25:19.248307+00:00
physical,PHY-100,Mechanical Keyboard,Peripherals,89.99,15,3,1.20,,,,2026-12-31T15:25:19.194265+00:00,2026-12-31T15:25:19.240930+00:00
```

## Testing

```bash
# Run full test suite (enforces >= 80% coverage via pyproject.toml)
python -m pytest

# Run with branch coverage breakdown
python -m pytest --cov=inventory_engine --cov-report=term-missing --cov-branch

# Generate HTML coverage report (open htmlcov/index.html)
python -m pytest --cov=inventory_engine --cov-report=html

# Code quality checks
ruff check .
ruff format --check .
python -m compileall -q src tests
```

### Verified Results

| Check | Result |
| --- | --- |
| **Test suite** | **104 passed** (unit + integration) |
| **Branch coverage** | **99.18%** (1,103 statements, 3 missed, 244 branches, 8 partial — target ≥ 80%) |
| **Ruff lint & format** | All checks passed, 33 files formatted |
| **Failure scenarios covered** | Negative price, negative quantity, duplicate SKU, missing product, insufficient stock, expired stock removal, invalid JSON, invalid CSV, missing storage file, permission/I/O errors, atomic write rollback, temp-cleanup failure, empty inventory |

## Project Structure

```text
python-inventory-management-engine/
├── .github/
│   └── workflows/
│       └── ci.yml                       # GitHub Actions CI (Python 3.11-3.13 + Windows)
├── src/
│   └── inventory_engine/
│       ├── __init__.py
│       ├── __main__.py                  # Entry point (`python -m inventory_engine`)
│       ├── exceptions.py                # Custom exception hierarchy
│       ├── models/
│       │   ├── __init__.py
│       │   ├── base.py                  # Abstract Product base class + validators
│       │   ├── physical.py              # PhysicalProduct
│       │   ├── perishable.py            # PerishableProduct
│       │   └── digital.py               # DigitalProduct
│       ├── repositories/
│       │   ├── __init__.py
│       │   ├── base.py                  # ProductRepository (ABC)
│       │   ├── base_repository.py       # BaseRepository (ABC save/load)
│       │   ├── serializers.py           # Registry-based dict <-> Product serializer
│       │   ├── file_repo.py             # FileProductRepository + atomic_write_text()
│       │   ├── memory_repo.py           # InMemoryProductRepository
│       │   ├── json_repo.py             # JsonProductRepository
│       │   ├── json_repository.py       # JSONRepository (BaseRepository)
│       │   ├── csv_repo.py              # CsvProductRepository
│       │   └── csv_repository.py        # CSVRepository (BaseRepository)
│       ├── services/
│       │   ├── __init__.py
│       │   └── inventory_service.py     # InventoryService business logic
│       └── cli/
│           ├── __init__.py
│           ├── formatter.py             # Pure terminal formatting helpers
│           └── app.py                   # Interactive InventoryCLI
├── tests/
│   ├── conftest.py                      # Shared fixtures
│   ├── unit/
│   │   ├── test_exceptions.py
│   │   ├── test_models.py
│   │   ├── test_serializers.py
│   │   └── test_inventory_service.py
│   └── integration/
│       ├── test_json_repository.py
│       ├── test_csv_repository.py
│       ├── test_repositories.py
│       └── test_cli.py
├── .gitignore
├── pyproject.toml
└── README.md
```

## Design Principles

- **Encapsulation:** Product state is stored in private attributes. Identity (`sku`), timestamps, and `quantity` are read-only properties—stock can only change via `add_stock()` and `remove_stock()`. Mutable fields validate inside setters, `update_details()` applies multi-field updates atomically, and repositories hand out defensive clones.
- **Inheritance:** `PhysicalProduct` and `DigitalProduct` extend `Product`; `PerishableProduct` extends `PhysicalProduct` (multi-level inheritance), reusing shared validation and state without duplication.
- **Polymorphism:** `InventoryService`, `ProductSerializer`, and terminal formatters operate on `Product` references while subclasses supply specialized `calculate_handling_cost()`, `calculate_inventory_value()`, `remove_stock()`, `get_extra_attributes()`, and `get_summary()` implementations. Similarly, `InventoryService` works interchangeably with any `ProductRepository`, and `JSONRepository` / `CSVRepository` share `BaseRepository`.
- **Abstraction:** `Product`, `ProductRepository`, `BaseRepository`, and `FileProductRepository` are abstract base classes (`abc.ABC`) enforcing explicit contracts while hiding format-specific I/O and atomic temp-file writes from callers.

## Future Improvements

- Stock movement audit log (`StockMovement` history with timestamps and reasons).
- SQLite repository implementation plugging directly into `ProductRepository` / `BaseRepository`.
- Soft delete / archival status alongside permanent delete.
- Additional product subclasses (e.g., `ElectronicsProduct` with warranty tracking).
- Optional REST API layer wrapping `InventoryService`.
- Static type checking with `mypy` in GitHub Actions CI.

## License

MIT
