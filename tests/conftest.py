"""Shared pytest fixtures for the inventory engine test suite."""

from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from inventory_engine.models import DigitalProduct, PerishableProduct, PhysicalProduct
from inventory_engine.repositories import (
    CsvProductRepository,
    InMemoryProductRepository,
    JsonProductRepository,
)
from inventory_engine.services import InventoryService


@pytest.fixture
def fixed_timestamp() -> datetime:
    return datetime(2026, 12, 31, 12, 0, tzinfo=UTC)


@pytest.fixture
def sample_physical(fixed_timestamp: datetime) -> PhysicalProduct:
    return PhysicalProduct(
        sku="PHY-001",
        name="Standing Desk",
        category="Furniture",
        unit_price="299.99",
        weight_kg="25.00",
        quantity=10,
        reorder_level=3,
        created_at=fixed_timestamp,
    )


@pytest.fixture
def sample_perishable(fixed_timestamp: datetime) -> PerishableProduct:
    return PerishableProduct(
        sku="PER-001",
        name="Almond Milk",
        category="Dairy",
        unit_price="4.50",
        weight_kg="1.00",
        expiry_date=date(2027, 2, 1),
        quantity=2,
        reorder_level=5,
        created_at=fixed_timestamp,
    )


@pytest.fixture
def sample_digital(fixed_timestamp: datetime) -> DigitalProduct:
    return DigitalProduct(
        sku="DIG-001",
        name="Architecture Ebook",
        category="Books",
        unit_price="39.00",
        download_url="https://example.com/books/arch.pdf",
        file_size_mb="18.75",
        quantity=50,
        reorder_level=10,
        created_at=fixed_timestamp,
    )


@pytest.fixture
def memory_repo() -> InMemoryProductRepository:
    return InMemoryProductRepository()


@pytest.fixture
def service(memory_repo: InMemoryProductRepository) -> InventoryService:
    return InventoryService(memory_repo)


@pytest.fixture
def json_repo(tmp_path: Path) -> JsonProductRepository:
    return JsonProductRepository(tmp_path / "inventory.json")


@pytest.fixture
def csv_repo(tmp_path: Path) -> CsvProductRepository:
    return CsvProductRepository(tmp_path / "inventory.csv")
