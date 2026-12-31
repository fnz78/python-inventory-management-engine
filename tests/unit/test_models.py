"""Unit tests for domain models, encapsulation, inheritance, and polymorphism."""

from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from inventory_engine.exceptions import (
    InsufficientStockError,
    InvalidProductError,
)
from inventory_engine.models import (
    DigitalProduct,
    PerishableProduct,
    PhysicalProduct,
    Product,
    normalize_sku,
)


def test_abstract_product_cannot_be_instantiated() -> None:
    with pytest.raises(TypeError):
        Product("SKU-1", "Item", "General", Decimal("10.00"))  # type: ignore[abstract]


def test_sku_normalization_and_validation() -> None:
    assert normalize_sku("  abc_12-x ") == "ABC_12-X"


@pytest.mark.parametrize(
    "bad_sku",
    [123, "", "   ", "A", "-ABC", "AB CD", "A" * 33, "SKU@123"],
)
def test_invalid_sku_raises_validation_error(bad_sku: object) -> None:
    with pytest.raises(InvalidProductError) as exc_info:
        normalize_sku(bad_sku)
    assert exc_info.value.field == "sku"


@pytest.mark.parametrize(
    "bad_price",
    [True, False, 12.5, "-0.01", "abc", Decimal("NaN"), Decimal("Infinity")],
)
def test_invalid_unit_price_raises_validation_error(bad_price: object) -> None:
    with pytest.raises(InvalidProductError) as exc_info:
        PhysicalProduct("PHY-01", "Box", "Packaging", bad_price, "1.00")  # type: ignore[arg-type]
    assert exc_info.value.field == "unit_price"


def test_negative_zero_price_normalizes_to_positive_zero() -> None:
    item = PhysicalProduct("PHY-00", "Freebie", "Promo", "-0.00", "0.50")
    assert item.unit_price == Decimal("0.00")
    assert not item.unit_price.is_signed()


@pytest.mark.parametrize("bad_name", [123, "", "   ", "X" * 121])
def test_invalid_name_and_category_raise_validation_error(bad_name: object) -> None:
    with pytest.raises(InvalidProductError):
        PhysicalProduct("PHY-01", bad_name, "Cat", "5.00", "1.00")  # type: ignore[arg-type]
    with pytest.raises(InvalidProductError):
        PhysicalProduct("PHY-01", "Valid", bad_name, "5.00", "1.00")  # type: ignore[arg-type]


@pytest.mark.parametrize("bad_int", [-1, 1.5, True, False, "5"])
def test_invalid_quantity_and_reorder_level(bad_int: object) -> None:
    with pytest.raises(InvalidProductError):
        PhysicalProduct("PHY-01", "Widget", "Tools", "5.00", "1.00", quantity=bad_int)  # type: ignore[arg-type]
    with pytest.raises(InvalidProductError):
        PhysicalProduct(
            "PHY-01", "Widget", "Tools", "5.00", "1.00", reorder_level=bad_int
        )  # type: ignore[arg-type]


def test_naive_datetime_rejected() -> None:
    with pytest.raises(InvalidProductError) as exc_info:
        PhysicalProduct(
            "PHY-01",
            "Widget",
            "Tools",
            "5.00",
            "1.00",
            created_at=datetime(2026, 1, 1, 12, 0),
        )
    assert exc_info.value.field == "created_at"

    with pytest.raises(InvalidProductError):
        PhysicalProduct(
            "PHY-01",
            "Widget",
            "Tools",
            "5.00",
            "1.00",
            created_at="2026-01-01",  # type: ignore[arg-type]
        )


def test_encapsulation_read_only_properties() -> None:
    item = PhysicalProduct("phy-10", "Drill", "Tools", "49.99", "2.00", quantity=10)
    assert item.sku == "PHY-10"
    assert item.quantity == 10

    with pytest.raises(AttributeError):
        item.sku = "OTHER"  # type: ignore[misc]
    with pytest.raises(AttributeError):
        item.quantity = 999  # type: ignore[misc]
    with pytest.raises(AttributeError):
        item.created_at = datetime.now(UTC)  # type: ignore[misc]
    with pytest.raises(AttributeError):
        item.updated_at = datetime.now(UTC)  # type: ignore[misc]


def test_property_setters_validate_and_update_timestamp() -> None:
    ts = datetime(2026, 1, 1, 0, 0, tzinfo=UTC)
    item = PhysicalProduct(
        "PHY-11",
        "Hammer",
        "Tools",
        "10.00",
        "1.20",
        created_at=ts,
        updated_at=ts,
    )
    item.name = "Heavy Hammer"
    item.category = "Hardware"
    item.unit_price = "15.555"
    item.reorder_level = 3
    item.weight_kg = "1.50"

    assert item.name == "Heavy Hammer"
    assert item.category == "Hardware"
    assert item.unit_price == Decimal("15.56")
    assert item.reorder_level == 3
    assert item.weight_kg == Decimal("1.50")
    assert item.updated_at > ts


def test_stock_add_remove_and_error_cases() -> None:
    item = PhysicalProduct(
        "PHY-12", "Bolt", "Hardware", "1.00", "0.10", quantity=5, reorder_level=2
    )
    assert not item.is_low_stock()

    item.add_stock(5)
    assert item.quantity == 10

    item.remove_stock(8)
    assert item.quantity == 2
    assert item.is_low_stock()

    item.remove_stock(2)
    assert item.quantity == 0

    with pytest.raises(InsufficientStockError) as exc_info:
        item.remove_stock(1)
    assert exc_info.value.available == 0
    assert exc_info.value.requested == 1
    assert item.quantity == 0


@pytest.mark.parametrize("bad_amount", [0, -3, 1.5, True, False, "2"])
def test_stock_rejects_invalid_amounts(bad_amount: object) -> None:
    item = PhysicalProduct("PHY-13", "Screw", "Hardware", "0.50", "0.05", quantity=10)
    with pytest.raises(InvalidProductError) as exc_add:
        item.add_stock(bad_amount)  # type: ignore[arg-type]
    assert exc_add.value.details["amount"] == bad_amount
    with pytest.raises(InvalidProductError) as exc_rem:
        item.remove_stock(bad_amount)  # type: ignore[arg-type]
    assert exc_rem.value.details["amount"] == bad_amount
    assert item.quantity == 10


def test_perishable_expiry_polymorphism_and_guards() -> None:
    today = date(2026, 6, 15)
    milk = PerishableProduct(
        "DAIRY-1",
        "Whole Milk",
        "Dairy",
        "4.00",
        "1.00",
        expiry_date=today,
        quantity=10,
    )

    assert isinstance(milk, PhysicalProduct)
    assert isinstance(milk, Product)
    assert milk.product_type == "perishable"
    assert not milk.is_expired(as_of=today)
    assert milk.calculate_inventory_value(as_of=today) == Decimal("40.00")
    assert milk.calculate_handling_cost() == Decimal(
        "7.50"
    )  # (0.50 + 0.25) * 1.00 * 10
    assert "[EXPIRED]" not in milk.get_summary(as_of=today)

    milk.remove_stock(3, as_of=today)
    assert milk.quantity == 7

    tomorrow = today + timedelta(days=1)
    assert milk.is_expired(as_of=tomorrow)
    assert milk.calculate_inventory_value(as_of=tomorrow) == Decimal("0.00")
    assert "[EXPIRED]" in milk.get_summary(as_of=tomorrow)

    with pytest.raises(InvalidProductError) as exc_info:
        milk.remove_stock(1, as_of=tomorrow)
    assert exc_info.value.details["expiry_date"] == today.isoformat()
    assert milk.quantity == 7

    # Invalid amount still raises InvalidProductError for quantity even when expired
    with pytest.raises(InvalidProductError) as exc_qty:
        milk.remove_stock(-1, as_of=tomorrow)
    assert exc_qty.value.field == "quantity"

    # Setter & validation
    new_date = date(2027, 1, 1)
    milk.expiry_date = new_date
    assert milk.expiry_date == new_date

    with pytest.raises(InvalidProductError):
        milk.expiry_date = datetime(2027, 1, 1, 12, 0)  # type: ignore[assignment]


def test_digital_product_polymorphism_and_validation() -> None:
    ebook = DigitalProduct(
        "DIG-1",
        "Python Guide",
        "Books",
        "29.99",
        "https://example.com/files/guide.pdf",
        "15.5",
        quantity=100,
    )
    assert ebook.product_type == "digital"
    assert ebook.calculate_handling_cost() == Decimal("0.00")
    assert ebook.calculate_inventory_value() == Decimal("2999.00")
    assert "15.50 MB" in ebook.get_summary()

    ebook.download_url = "http://cdn.example.org/new.pdf"
    ebook.file_size_mb = "20.00"
    assert ebook.download_url == "http://cdn.example.org/new.pdf"
    assert ebook.file_size_mb == Decimal("20.00")


@pytest.mark.parametrize(
    "bad_url",
    [
        123,
        "",
        "example.com/file",
        "ftp://example.com/file",
        "https://bad url.com",
        "https://",
    ],
)
def test_digital_invalid_url_raises_validation_error(bad_url: object) -> None:
    with pytest.raises(InvalidProductError) as exc_info:
        DigitalProduct("DIG-2", "App", "Software", "9.99", bad_url, "5.0")  # type: ignore[arg-type]
    assert exc_info.value.field == "download_url"


def test_zero_weight_and_zero_file_size_rejected() -> None:
    with pytest.raises(InvalidProductError):
        PhysicalProduct("PHY-20", "Air", "Misc", "1.00", "0.00")
    with pytest.raises(InvalidProductError):
        DigitalProduct(
            "DIG-20", "Empty", "Misc", "1.00", "https://example.com/a", "0.00"
        )


def test_atomic_update_details_and_immutable_field_rejection() -> None:
    item = PhysicalProduct("PHY-30", "Lamp", "Home", "25.00", "1.50", quantity=4)
    item.update_details()  # no-op

    # Partial failure must leave all fields untouched
    with pytest.raises(InvalidProductError):
        item.update_details(name="Updated Lamp", unit_price="-5.00")
    assert item.name == "Lamp"
    assert item.unit_price == Decimal("25.00")

    # Immutable / unknown fields rejected
    with pytest.raises(InvalidProductError):
        item.update_details(sku="NEW-SKU")
    with pytest.raises(InvalidProductError):
        item.update_details(quantity=99)
    with pytest.raises(InvalidProductError):
        item.update_details(nonexistent="x")

    item.update_details(name="Desk Lamp", unit_price="30.00", weight_kg="2.00")
    assert item.name == "Desk Lamp"
    assert item.unit_price == Decimal("30.00")
    assert item.weight_kg == Decimal("2.00")


def test_equality_clone_and_repr() -> None:
    original = PerishableProduct(
        "FOOD-1",
        "Yogurt",
        "Dairy",
        "3.50",
        "0.50",
        expiry_date=date(2027, 3, 1),
        quantity=6,
    )
    cloned = original.clone()
    assert cloned == original
    assert cloned is not original
    assert "PerishableProduct" in repr(original)
    assert original != "not-a-product"
    cloned.add_stock(1)
    assert cloned != original


def test_polymorphic_iteration_across_subclasses() -> None:
    as_of = date(2026, 6, 15)
    catalog: list[Product] = [
        PhysicalProduct("P-1", "Chair", "Furniture", "100.00", "5.00", quantity=2),
        PerishableProduct(
            "F-1",
            "Bread",
            "Bakery",
            "5.00",
            "0.50",
            expiry_date=date(2026, 6, 1),
            quantity=10,
        ),
        DigitalProduct(
            "D-1",
            "Course",
            "Ed",
            "50.00",
            "https://example.com/c",
            "200.00",
            quantity=3,
        ),
    ]
    total_value = sum(
        (p.calculate_inventory_value(as_of=as_of) for p in catalog), Decimal("0.00")
    )
    total_handling = sum(
        (p.calculate_handling_cost() for p in catalog), Decimal("0.00")
    )
    assert total_value == Decimal("350.00")  # 200 + 0 (expired) + 150
    assert total_handling == Decimal("8.75")  # 5.00 + 3.75 + 0.00


def test_boundary_lengths_rounding_and_zero_values() -> None:
    min_sku = "A1"
    max_sku = "A" + "1" * 31
    max_name = "N" * 120
    max_category = "C" * 60

    item = PhysicalProduct(
        sku=min_sku,
        name=max_name,
        category=max_category,
        unit_price="1.005",
        weight_kg="2.00",
        quantity=0,
        reorder_level=0,
    )
    assert item.sku == min_sku
    assert item.unit_price == Decimal("1.01")
    assert item.is_low_stock()
    assert item.calculate_handling_cost() == Decimal("0.00")

    item.add_stock(1)
    assert not item.is_low_stock()

    item2 = PhysicalProduct(max_sku, "Item", "Cat", "0.00", "0.01", quantity=5)
    assert item2.sku == max_sku
    assert item2.unit_price == Decimal("0.00")
    assert item2.calculate_inventory_value() == Decimal("0.00")

    with pytest.raises(InvalidProductError):
        PhysicalProduct("PHY-CAT", "Item", "C" * 61, "1.00", "1.00")


def test_non_utc_timezone_normalized_and_stock_timestamps() -> None:
    ist = timezone(timedelta(hours=5, minutes=30))
    created = datetime(2026, 6, 1, 10, 30, tzinfo=ist)
    item = PhysicalProduct(
        "PHY-TZ",
        "Timer",
        "Tools",
        "12.00",
        "0.25",
        quantity=3,
        created_at=created,
        updated_at=created,
    )
    assert item.created_at == datetime(2026, 6, 1, 5, 0, tzinfo=UTC)
    assert item.updated_at == item.created_at

    item.add_stock(2)
    assert item.created_at == datetime(2026, 6, 1, 5, 0, tzinfo=UTC)
    assert item.updated_at >= item.created_at


def test_perishable_leap_day_default_as_of_and_atomic_update() -> None:
    past = date.today() - timedelta(days=1)
    future = date.today() + timedelta(days=30)

    expired_item = PerishableProduct(
        "EXP-1", "Salad", "Fresh", "6.00", "0.30", expiry_date=past, quantity=5
    )
    assert expired_item.is_expired()  # default as_of=None uses today
    with pytest.raises(InvalidProductError) as exc_exp:
        expired_item.remove_stock(10)  # expiry guard triggers before insufficient stock
    assert exc_exp.value.field == "expiry_date"

    leap_item = PerishableProduct(
        "LEAP-1",
        "Cheese",
        "Dairy",
        "8.00",
        "0.50",
        expiry_date=date(2028, 2, 29),
        quantity=4,
    )
    assert not leap_item.is_expired(as_of=date(2028, 2, 29))
    assert leap_item.is_expired(as_of=date(2028, 3, 1))

    with pytest.raises(InvalidProductError):
        leap_item.update_details(name="Aged Cheese", expiry_date="2028-03-01")
    assert leap_item.name == "Cheese"
    assert leap_item.expiry_date == date(2028, 2, 29)

    fresh_item = PerishableProduct(
        "FRSH-1", "Juice", "Drinks", "3.00", "1.00", expiry_date=future, quantity=2
    )
    assert not fresh_item.is_expired()
    with pytest.raises(InsufficientStockError):
        fresh_item.remove_stock(5)


def test_digital_atomic_update_invalid_setters_and_cross_type_inequality() -> None:
    ts = datetime(2026, 6, 1, 0, 0, tzinfo=UTC)
    digital = DigitalProduct(
        "SAME-1",
        "Item",
        "Cat",
        "10.00",
        "https://example.com/a.zip",
        "5.00",
        quantity=2,
        created_at=ts,
        updated_at=ts,
    )
    physical = PhysicalProduct(
        "SAME-1",
        "Item",
        "Cat",
        "10.00",
        "1.00",
        quantity=2,
        created_at=ts,
        updated_at=ts,
    )
    assert digital != physical

    with pytest.raises(InvalidProductError):
        digital.update_details(
            download_url="ftp://bad.example.com", file_size_mb="10.00"
        )
    assert digital.download_url == "https://example.com/a.zip"
    assert digital.file_size_mb == Decimal("5.00")

    with pytest.raises(InvalidProductError):
        digital.file_size_mb = True  # type: ignore[assignment]
    with pytest.raises(InvalidProductError):
        digital.download_url = "   "
    with pytest.raises(InvalidProductError):
        physical.weight_kg = 1.25  # type: ignore[assignment]
    with pytest.raises(InvalidProductError):
        physical.weight_kg = "-2.00"
