"""Unit tests for ProductSerializer."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from inventory_engine.exceptions import InvalidProductError, PersistenceError
from inventory_engine.models import DigitalProduct, PerishableProduct, PhysicalProduct
from inventory_engine.repositories import ProductSerializer


def test_round_trip_all_product_subclasses() -> None:
    serializer = ProductSerializer()
    ts = datetime(2026, 12, 31, 10, 30, tzinfo=UTC)
    items = [
        PhysicalProduct(
            "P-1", "Desk", "Furniture", "199.99", "12.50", quantity=3, created_at=ts
        ),
        PerishableProduct(
            "F-1",
            "Cheese",
            "Dairy",
            "6.49",
            "0.40",
            expiry_date=date(2027, 2, 1),
            quantity=8,
            created_at=ts,
        ),
        DigitalProduct(
            "D-1",
            "IDE License",
            "Software",
            "89.00",
            "https://example.com/ide",
            "450.25",
            quantity=15,
            created_at=ts,
        ),
    ]

    for original in items:
        data = serializer.to_dict(original)
        restored = serializer.from_dict(data)
        assert restored == original
        assert type(restored) is type(original)
        assert isinstance(data["unit_price"], str)


def test_to_dict_rejects_non_product() -> None:
    serializer = ProductSerializer()
    with pytest.raises(PersistenceError):
        serializer.to_dict("not-a-product")  # type: ignore[arg-type]


def test_from_dict_rejects_invalid_payloads() -> None:
    serializer = ProductSerializer()
    base = serializer.to_dict(
        PhysicalProduct("P-1", "Desk", "Furniture", "10.00", "2.00")
    )

    with pytest.raises(PersistenceError) as exc_info:
        serializer.from_dict("bad", record_index=3)  # type: ignore[arg-type]
    assert exc_info.value.record_index == 3

    missing = dict(base)
    del missing["name"]
    with pytest.raises(PersistenceError):
        serializer.from_dict(missing)

    non_str_type = dict(base, product_type=123)
    with pytest.raises(PersistenceError):
        serializer.from_dict(non_str_type)

    unknown_type = dict(base, product_type="quantum")
    with pytest.raises(PersistenceError):
        serializer.from_dict(unknown_type)

    bad_qty_bool = dict(base, quantity=True)
    with pytest.raises(PersistenceError):
        serializer.from_dict(bad_qty_bool)

    bad_qty_str = dict(base, quantity="two")
    with pytest.raises(PersistenceError):
        serializer.from_dict(bad_qty_str)

    bad_dt_naive = dict(base, created_at="2026-01-01T12:00:00")
    with pytest.raises(PersistenceError):
        serializer.from_dict(bad_dt_naive)

    bad_dt_format = dict(base, created_at="not-a-date")
    with pytest.raises(PersistenceError) as exc_dt:
        serializer.from_dict(bad_dt_format)
    assert isinstance(exc_dt.value.__cause__, ValueError)

    bad_dt_type = dict(base, created_at=12345)
    with pytest.raises(PersistenceError):
        serializer.from_dict(bad_dt_type)

    bad_price = dict(base, unit_price="-9.99")
    with pytest.raises(PersistenceError) as exc_price:
        serializer.from_dict(bad_price)
    assert isinstance(exc_price.value.__cause__, InvalidProductError)


def test_from_dict_rejects_invalid_perishable_date() -> None:
    serializer = ProductSerializer()
    data = serializer.to_dict(
        PerishableProduct(
            "F-1", "Milk", "Dairy", "3.00", "1.00", expiry_date=date(2027, 1, 5)
        )
    )

    with pytest.raises(PersistenceError) as exc_date:
        serializer.from_dict(dict(data, expiry_date="not-a-date"))
    assert isinstance(exc_date.value.__cause__, ValueError)

    with pytest.raises(PersistenceError):
        serializer.from_dict(dict(data, expiry_date=20270105))


def test_from_dict_parses_string_integers_from_csv() -> None:
    serializer = ProductSerializer()
    data = serializer.to_dict(
        PhysicalProduct("P-2", "Pen", "Office", Decimal("1.25"), "0.05", quantity=4)
    )
    data["quantity"] = "4"
    data["reorder_level"] = "5"
    restored = serializer.from_dict(data)
    assert restored.quantity == 4
    assert restored.reorder_level == 5
