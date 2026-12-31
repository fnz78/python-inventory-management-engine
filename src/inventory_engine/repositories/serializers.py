"""Registry-based serializer converting Product instances to and from dictionaries."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any

from inventory_engine.exceptions import InvalidProductError, PersistenceError
from inventory_engine.models.base import Product
from inventory_engine.models.digital import DigitalProduct
from inventory_engine.models.perishable import PerishableProduct
from inventory_engine.models.physical import PhysicalProduct

BASE_FIELDS = (
    "product_type",
    "sku",
    "name",
    "category",
    "unit_price",
    "quantity",
    "reorder_level",
    "created_at",
    "updated_at",
)

ProductFactory = Callable[[dict[str, Any]], Product]


def _parse_int(value: Any, field: str, record_index: int | None) -> int:
    if isinstance(value, bool):
        raise PersistenceError(
            f"Field '{field}' cannot be a boolean.", record_index=record_index
        )
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        cleaned = value.strip()
        if cleaned and (
            cleaned.isdigit() or (cleaned.startswith("-") and cleaned[1:].isdigit())
        ):
            return int(cleaned)
    raise PersistenceError(
        f"Field '{field}' must be an integer.", record_index=record_index
    )


def _parse_date(value: Any, field: str, record_index: int | None) -> date:
    if isinstance(value, str):
        cleaned = value.strip()
        try:
            return date.fromisoformat(cleaned)
        except ValueError as exc:
            raise PersistenceError(
                f"Field '{field}' must be a valid ISO date (YYYY-MM-DD).",
                record_index=record_index,
            ) from exc
    raise PersistenceError(
        f"Field '{field}' must be an ISO date string.",
        record_index=record_index,
    )


def _parse_datetime(value: Any, field: str, record_index: int | None) -> datetime:
    if isinstance(value, str):
        cleaned = value.strip()
        try:
            parsed = datetime.fromisoformat(cleaned)
        except ValueError as exc:
            raise PersistenceError(
                f"Field '{field}' must be a valid ISO datetime.",
                record_index=record_index,
            ) from exc
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise PersistenceError(
                f"Field '{field}' must include timezone information.",
                record_index=record_index,
            )
        return parsed.astimezone(UTC)
    raise PersistenceError(
        f"Field '{field}' must be an ISO datetime string.",
        record_index=record_index,
    )


def _require_fields(
    data: dict[str, Any],
    fields: tuple[str, ...],
    record_index: int | None,
) -> None:
    missing = [f for f in fields if f not in data or data[f] is None or data[f] == ""]
    if missing:
        raise PersistenceError(
            f"Missing required field(s): {', '.join(missing)}.",
            record_index=record_index,
        )


def _build_physical(data: dict[str, Any], record_index: int | None) -> PhysicalProduct:
    _require_fields(data, ("weight_kg",), record_index)
    return PhysicalProduct(
        sku=data["sku"],
        name=data["name"],
        category=data["category"],
        unit_price=data["unit_price"],
        weight_kg=data["weight_kg"],
        quantity=_parse_int(data["quantity"], "quantity", record_index),
        reorder_level=_parse_int(data["reorder_level"], "reorder_level", record_index),
        created_at=_parse_datetime(data["created_at"], "created_at", record_index),
        updated_at=_parse_datetime(data["updated_at"], "updated_at", record_index),
    )


def _build_perishable(
    data: dict[str, Any], record_index: int | None
) -> PerishableProduct:
    _require_fields(data, ("weight_kg", "expiry_date"), record_index)
    return PerishableProduct(
        sku=data["sku"],
        name=data["name"],
        category=data["category"],
        unit_price=data["unit_price"],
        weight_kg=data["weight_kg"],
        expiry_date=_parse_date(data["expiry_date"], "expiry_date", record_index),
        quantity=_parse_int(data["quantity"], "quantity", record_index),
        reorder_level=_parse_int(data["reorder_level"], "reorder_level", record_index),
        created_at=_parse_datetime(data["created_at"], "created_at", record_index),
        updated_at=_parse_datetime(data["updated_at"], "updated_at", record_index),
    )


def _build_digital(data: dict[str, Any], record_index: int | None) -> DigitalProduct:
    _require_fields(data, ("download_url", "file_size_mb"), record_index)
    return DigitalProduct(
        sku=data["sku"],
        name=data["name"],
        category=data["category"],
        unit_price=data["unit_price"],
        download_url=data["download_url"],
        file_size_mb=data["file_size_mb"],
        quantity=_parse_int(data["quantity"], "quantity", record_index),
        reorder_level=_parse_int(data["reorder_level"], "reorder_level", record_index),
        created_at=_parse_datetime(data["created_at"], "created_at", record_index),
        updated_at=_parse_datetime(data["updated_at"], "updated_at", record_index),
    )


class ProductSerializer:
    """Serializes and deserializes polymorphic Product subclasses via a registry."""

    def __init__(self) -> None:
        self._factories: dict[str, Callable[[dict[str, Any], int | None], Product]] = {}
        self.register("physical", _build_physical)
        self.register("perishable", _build_perishable)
        self.register("digital", _build_digital)

    def register(
        self,
        product_type: str,
        factory: Callable[[dict[str, Any], int | None], Product],
    ) -> None:
        """Register a factory function for a product_type discriminator."""
        self._factories[product_type.strip().lower()] = factory

    def to_dict(self, product: Product) -> dict[str, Any]:
        """Convert any registered Product instance into a JSON/CSV-friendly dict."""
        if not isinstance(product, Product):
            raise PersistenceError("Expected a Product instance for serialization.")
        payload: dict[str, Any] = {
            "product_type": product.product_type,
            "sku": product.sku,
            "name": product.name,
            "category": product.category,
            "unit_price": str(product.unit_price),
            "quantity": product.quantity,
            "reorder_level": product.reorder_level,
            "created_at": product.created_at.isoformat(),
            "updated_at": product.updated_at.isoformat(),
        }
        payload.update(product.get_extra_attributes())
        return payload

    def from_dict(
        self, data: dict[str, Any], record_index: int | None = None
    ) -> Product:
        """Construct the appropriate Product subclass from a serialized dictionary."""
        if not isinstance(data, dict):
            raise PersistenceError(
                "Product record must be a mapping/object.",
                record_index=record_index,
            )
        _require_fields(data, BASE_FIELDS, record_index)
        raw_type = data["product_type"]
        if not isinstance(raw_type, str):
            raise PersistenceError(
                "Field 'product_type' must be a string.",
                record_index=record_index,
            )
        factory = self._factories.get(raw_type.strip().lower())
        if factory is None:
            raise PersistenceError(
                f"Unknown product_type '{raw_type}'.",
                record_index=record_index,
            )
        try:
            return factory(data, record_index)
        except InvalidProductError as exc:
            raise PersistenceError(
                f"Invalid product data: {exc.message}",
                record_index=record_index,
            ) from exc
