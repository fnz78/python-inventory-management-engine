"""Unit tests for InventoryService."""

from datetime import date
from decimal import Decimal

import pytest

from inventory_engine.exceptions import (
    DuplicateProductError,
    InsufficientStockError,
    InvalidProductError,
    ProductNotFoundError,
)
from inventory_engine.models import DigitalProduct, PerishableProduct, PhysicalProduct
from inventory_engine.repositories import (
    CsvProductRepository,
    InMemoryProductRepository,
    JsonProductRepository,
)
from inventory_engine.services import InventoryService


def test_crud_operations(
    service: InventoryService,
    sample_physical: PhysicalProduct,
) -> None:
    assert service.repository is not None
    added = service.add_product(sample_physical)
    assert added == sample_physical

    with pytest.raises(DuplicateProductError):
        service.add_product(sample_physical)

    fetched = service.get_product("phy-001")
    assert fetched.sku == "PHY-001"

    updated = service.update_product(
        "phy-001", name="Electric Desk", unit_price="349.99"
    )
    assert updated.name == "Electric Desk"
    assert updated.unit_price == Decimal("349.99")

    # Failed atomic update preserves stored product
    with pytest.raises(InvalidProductError):
        service.update_product("PHY-001", name="Should Not Persist", unit_price="-1.00")
    assert service.get_product("PHY-001").name == "Electric Desk"

    service.delete_product("phy-001")
    with pytest.raises(ProductNotFoundError):
        service.get_product("PHY-001")


def test_filtering_and_search(
    service: InventoryService,
    sample_physical: PhysicalProduct,
    sample_perishable: PerishableProduct,
    sample_digital: DigitalProduct,
) -> None:
    for item in (sample_physical, sample_perishable, sample_digital):
        service.add_product(item)

    assert [p.sku for p in service.list_products()] == ["DIG-001", "PER-001", "PHY-001"]
    assert [p.sku for p in service.list_products(category="dairy")] == ["PER-001"]
    assert [p.sku for p in service.list_products(product_type="digital")] == ["DIG-001"]
    assert [p.sku for p in service.list_products(search_query="desk")] == ["PHY-001"]
    assert [p.sku for p in service.list_products(search_query="per-0")] == ["PER-001"]


def test_stock_operations_and_alerts(
    service: InventoryService,
    sample_physical: PhysicalProduct,
    sample_perishable: PerishableProduct,
) -> None:
    service.add_product(sample_physical)
    service.add_product(sample_perishable)

    restocked = service.add_stock("phy-001", 5)
    assert restocked.quantity == 15

    reduced = service.remove_stock("phy-001", 12)
    assert reduced.quantity == 3
    assert [p.sku for p in service.get_low_stock_products()] == ["PER-001", "PHY-001"]

    with pytest.raises(InsufficientStockError):
        service.remove_stock("PHY-001", 10)

    after_expiry = date(2027, 2, 2)
    assert [p.sku for p in service.get_expired_products(as_of=after_expiry)] == [
        "PER-001"
    ]
    with pytest.raises(InvalidProductError) as exc_info:
        service.remove_stock("PER-001", 1, as_of=after_expiry)
    assert exc_info.value.field == "expiry_date"


def test_valuation_and_handling_cost(
    service: InventoryService,
    sample_physical: PhysicalProduct,
    sample_perishable: PerishableProduct,
    sample_digital: DigitalProduct,
) -> None:
    for item in (sample_physical, sample_perishable, sample_digital):
        service.add_product(item)

    before_expiry = date(2027, 1, 15)
    after_expiry = date(2027, 3, 1)

    assert service.calculate_total_value(as_of=before_expiry) == Decimal("4958.90")
    assert service.calculate_total_value(as_of=after_expiry) == Decimal("4949.90")
    assert service.calculate_total_handling_cost() == Decimal("126.50")


def test_export_and_import_between_json_and_csv(
    json_repo: JsonProductRepository,
    csv_repo: CsvProductRepository,
    sample_physical: PhysicalProduct,
    sample_perishable: PerishableProduct,
    sample_digital: DigitalProduct,
) -> None:
    json_service = InventoryService(json_repo)
    for item in (sample_physical, sample_perishable, sample_digital):
        json_service.add_product(item)

    assert json_service.export_to(csv_repo) == 3
    assert len(csv_repo.list_all()) == 3

    with pytest.raises(DuplicateProductError):
        json_service.export_to(csv_repo, overwrite=False)

    assert json_service.export_to(csv_repo, overwrite=True) == 3

    target_service = InventoryService(InMemoryProductRepository())
    assert target_service.import_from(csv_repo) == 3
    with pytest.raises(DuplicateProductError):
        target_service.import_from(csv_repo, overwrite=False)
    assert target_service.import_from(csv_repo, overwrite=True) == 3
    assert target_service.get_product("DIG-001") == sample_digital


def test_in_memory_repository_initial_products_and_errors(
    sample_physical: PhysicalProduct,
) -> None:
    repo = InMemoryProductRepository([sample_physical])
    assert repo.exists("phy-001")
    with pytest.raises(ProductNotFoundError):
        repo.update(PhysicalProduct("NEW-1", "Missing", "Misc", "1.00", "1.00"))
    with pytest.raises(ProductNotFoundError):
        repo.delete("NOPE")


def test_get_all_search_and_total_inventory_value(
    service: InventoryService,
    sample_physical: PhysicalProduct,
    sample_perishable: PerishableProduct,
    sample_digital: DigitalProduct,
) -> None:
    assert service.get_all_products() == []
    assert service.get_total_inventory_value() == Decimal("0.00")
    assert service.search_products("desk") == []

    for item in (sample_physical, sample_perishable, sample_digital):
        service.add_product(item)

    assert [p.sku for p in service.get_all_products()] == [
        "DIG-001",
        "PER-001",
        "PHY-001",
    ]
    assert [p.sku for p in service.search_products("STANDING")] == ["PHY-001"]
    assert [p.sku for p in service.search_products("dig-")] == ["DIG-001"]
    assert [p.sku for p in service.search_products("milk")] == ["PER-001"]
    assert service.search_products("   ") == []
    assert service.search_products("nonexistent") == []

    before_expiry = date(2027, 1, 15)
    after_expiry = date(2027, 3, 1)
    assert service.get_total_inventory_value(as_of=before_expiry) == Decimal("4958.90")
    assert service.get_total_inventory_value(as_of=after_expiry) == Decimal("4949.90")


def test_service_missing_and_invalid_stock_operations(
    service: InventoryService,
    sample_physical: PhysicalProduct,
) -> None:
    with pytest.raises(ProductNotFoundError):
        service.get_product("MISSING-1")
    with pytest.raises(ProductNotFoundError):
        service.update_product("MISSING-1", name="Ghost")
    with pytest.raises(ProductNotFoundError):
        service.delete_product("MISSING-1")
    with pytest.raises(ProductNotFoundError):
        service.add_stock("MISSING-1", 5)
    with pytest.raises(ProductNotFoundError):
        service.remove_stock("MISSING-1", 5)

    service.add_product(sample_physical)
    with pytest.raises(InvalidProductError):
        service.add_stock("PHY-001", 0)
    with pytest.raises(InvalidProductError):
        service.remove_stock("PHY-001", -2)
    with pytest.raises(InvalidProductError):
        service.get_product("X")  # invalid SKU format

    # Removing exact remaining stock succeeds and leaves 0 (never negative)
    emptied = service.remove_stock("PHY-001", 10)
    assert emptied.quantity == 0
    with pytest.raises(InsufficientStockError):
        service.remove_stock("PHY-001", 1)
    assert service.get_product("PHY-001").quantity == 0


def test_service_supports_dependency_injection_with_custom_repo(
    json_repo: JsonProductRepository,
    sample_physical: PhysicalProduct,
    sample_digital: DigitalProduct,
) -> None:
    svc = InventoryService(json_repo)
    svc.add_product(sample_physical)
    svc.add_product(sample_digital)

    # Re-reading directly from the injected repository proves decoupling from storage details
    assert [p.sku for p in svc.get_all_products()] == ["DIG-001", "PHY-001"]
    assert svc.get_total_inventory_value() == Decimal("4949.90")
    svc.delete_product("DIG-001")
    assert [p.sku for p in json_repo.list_all()] == ["PHY-001"]
