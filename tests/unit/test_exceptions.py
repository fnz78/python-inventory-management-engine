"""Unit tests for the custom exception hierarchy and exception chaining."""

from pathlib import Path

from inventory_engine.exceptions import (
    CSVStorageError,
    DuplicateProductError,
    InsufficientStockError,
    InvalidProductError,
    InventoryError,
    JSONStorageError,
    PersistenceError,
    ProductNotFoundError,
)


def test_exact_exception_inheritance_hierarchy() -> None:
    assert InventoryError.__bases__ == (Exception,)
    assert InvalidProductError.__bases__ == (InventoryError,)
    assert ProductNotFoundError.__bases__ == (InventoryError,)
    assert InsufficientStockError.__bases__ == (InventoryError,)
    assert DuplicateProductError.__bases__ == (InventoryError,)
    assert PersistenceError.__bases__ == (InventoryError,)
    assert JSONStorageError.__bases__ == (PersistenceError,)
    assert CSVStorageError.__bases__ == (PersistenceError,)

    assert issubclass(JSONStorageError, InventoryError)
    assert issubclass(CSVStorageError, InventoryError)


def test_base_inventory_error_message_and_details_copy() -> None:
    raw_details = {"operation": "add"}
    err = InventoryError("Inventory failure", details=raw_details)
    raw_details["operation"] = "mutated"

    assert str(err) == "Inventory failure"
    assert err.message == "Inventory failure"
    assert err.details == {"operation": "add"}

    plain = InventoryError("Plain message")
    assert plain.details == {}


def test_invalid_product_error_attributes_and_details() -> None:
    err = InvalidProductError(
        "Invalid price", field="unit_price", details={"value": "-5"}
    )
    assert err.field == "unit_price"
    assert err.message == "Invalid price"
    assert err.details == {"value": "-5", "field": "unit_price"}

    no_field = InvalidProductError("General invalid product")
    assert no_field.field is None
    assert no_field.details == {}


def test_product_not_found_and_duplicate_product_errors() -> None:
    missing = ProductNotFoundError("SKU-404")
    assert missing.sku == "SKU-404"
    assert "SKU-404" in str(missing)
    assert missing.details == {"sku": "SKU-404"}

    custom_missing = ProductNotFoundError("SKU-404", message="Custom missing text")
    assert str(custom_missing) == "Custom missing text"

    duplicate = DuplicateProductError("SKU-001")
    assert duplicate.sku == "SKU-001"
    assert "already exists" in str(duplicate)
    assert duplicate.details == {"sku": "SKU-001"}

    custom_dup = DuplicateProductError("SKU-001", message="Already registered")
    assert str(custom_dup) == "Already registered"


def test_insufficient_stock_error_attributes_and_message() -> None:
    err = InsufficientStockError("SKU-1", requested=10, available=3)
    assert err.sku == "SKU-1"
    assert err.requested == 10
    assert err.available == 3
    assert "requested 10" in str(err)
    assert "available 3" in str(err)
    assert err.details == {"sku": "SKU-1", "requested": 10, "available": 3}

    custom = InsufficientStockError(
        "SKU-1", requested=5, available=2, message="Not enough units"
    )
    assert str(custom) == "Not enough units"


def test_persistence_json_and_csv_storage_errors() -> None:
    base_err = PersistenceError("Serialization failed", record_index=1)
    assert base_err.path is None
    assert base_err.record_index == 1
    assert base_err.details == {"record_index": 1}

    json_path = Path("data/inventory.json")
    json_err = JSONStorageError(json_path)
    assert json_err.path == json_path
    assert "inventory.json" in str(json_err)
    assert json_err.details == {"path": str(json_path)}

    json_custom = JSONStorageError(json_path, message="Corrupt JSON", record_index=0)
    assert str(json_custom) == "Corrupt JSON"
    assert json_custom.record_index == 0
    assert json_custom.details == {"path": str(json_path), "record_index": 0}

    csv_path = Path("data/inventory.csv")
    csv_err = CSVStorageError(csv_path)
    assert csv_err.path == csv_path
    assert "inventory.csv" in str(csv_err)
    assert csv_err.details == {"path": str(csv_path)}

    csv_custom = CSVStorageError(
        csv_path, message="Missing CSV columns", record_index=2
    )
    assert str(csv_custom) == "Missing CSV columns"
    assert csv_custom.record_index == 2
    assert csv_custom.details == {"path": str(csv_path), "record_index": 2}


def test_exception_chaining_preserves_root_cause() -> None:
    root = ValueError("bad decimal literal")
    try:
        try:
            raise root
        except ValueError as exc:
            raise JSONStorageError(
                Path("inventory.json"), "Failed to parse price"
            ) from exc
    except JSONStorageError as caught:
        assert caught.__cause__ is root
        assert isinstance(caught, PersistenceError)
        assert isinstance(caught, InventoryError)
