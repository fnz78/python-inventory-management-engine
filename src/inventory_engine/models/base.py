"""Abstract base Product model and shared domain validation helpers."""

from __future__ import annotations

import copy
import re
from abc import ABC, abstractmethod
from collections.abc import Callable
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from inventory_engine.exceptions import (
    InsufficientStockError,
    InvalidProductError,
)

SKU_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,31}$")
MONEY_QUANT = Decimal("0.01")


def utc_now() -> datetime:
    """Return the current timezone-aware UTC timestamp."""
    return datetime.now(UTC)


def normalize_sku(sku: Any) -> str:
    """Strip, uppercase, and validate a product SKU."""
    if not isinstance(sku, str):
        raise InvalidProductError("SKU must be a string.", field="sku")
    normalized = sku.strip().upper()
    if not SKU_PATTERN.fullmatch(normalized):
        raise InvalidProductError(
            "SKU must be 2-32 chars, start with alphanumeric, and contain only A-Z, 0-9, '_' or '-'.",
            field="sku",
        )
    return normalized


def validate_non_empty_str(value: Any, field: str, max_length: int) -> str:
    """Validate a required string field after stripping outer whitespace."""
    if not isinstance(value, str):
        raise InvalidProductError(f"{field} must be a string.", field=field)
    cleaned = value.strip()
    if not cleaned:
        raise InvalidProductError(f"{field} cannot be empty.", field=field)
    if len(cleaned) > max_length:
        raise InvalidProductError(
            f"{field} cannot exceed {max_length} characters.",
            field=field,
        )
    return cleaned


def validate_non_negative_int(value: Any, field: str) -> int:
    """Validate a non-negative integer while rejecting booleans."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidProductError(f"{field} must be an integer.", field=field)
    if value < 0:
        raise InvalidProductError(f"{field} cannot be negative.", field=field)
    return value


def validate_positive_stock_amount(value: Any, sku: str) -> int:
    """Validate a stock adjustment amount as a strictly positive integer."""
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise InvalidProductError(
            f"Invalid stock quantity '{value}' for SKU '{sku}'; must be a positive integer.",
            field="quantity",
            details={"sku": sku, "amount": value},
        )
    return value


def validate_decimal(
    value: Any,
    field: str,
    *,
    allow_zero: bool = True,
    quant: Decimal = MONEY_QUANT,
) -> Decimal:
    """Validate and quantize a finite Decimal value (rejecting bool and float)."""
    if isinstance(value, (bool, float)):
        raise InvalidProductError(
            f"{field} must be a Decimal, integer, or numeric string (not {type(value).__name__}).",
            field=field,
        )
    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise InvalidProductError(
            f"{field} must be a valid decimal number.", field=field
        ) from exc

    if not dec.is_finite():
        raise InvalidProductError(f"{field} must be a finite number.", field=field)

    quantized = dec.quantize(quant, rounding=ROUND_HALF_UP)
    if quantized == 0:
        quantized = Decimal(0).quantize(quant)

    if allow_zero:
        if quantized < 0:
            raise InvalidProductError(f"{field} cannot be negative.", field=field)
    elif quantized <= 0:
        raise InvalidProductError(f"{field} must be greater than zero.", field=field)

    return quantized


def validate_utc_datetime(value: Any, field: str) -> datetime:
    """Validate that a timestamp is a timezone-aware datetime normalized to UTC."""
    if not isinstance(value, datetime):
        raise InvalidProductError(f"{field} must be a datetime instance.", field=field)
    if value.tzinfo is None or value.utcoffset() is None:
        raise InvalidProductError(f"{field} must be timezone-aware.", field=field)
    return value.astimezone(UTC)


class Product(ABC):
    """Abstract base class representing an inventory product."""

    def __init__(
        self,
        sku: str,
        name: str,
        category: str,
        unit_price: Decimal | int | str,
        quantity: int = 0,
        reorder_level: int = 5,
        created_at: datetime | None = None,
        updated_at: datetime | None = None,
    ) -> None:
        self._sku = normalize_sku(sku)
        self._name = validate_non_empty_str(name, "name", max_length=120)
        self._category = validate_non_empty_str(category, "category", max_length=60)
        self._unit_price = validate_decimal(unit_price, "unit_price", allow_zero=True)
        self._quantity = validate_non_negative_int(quantity, "quantity")
        self._reorder_level = validate_non_negative_int(reorder_level, "reorder_level")

        now = utc_now()
        self._created_at = (
            now
            if created_at is None
            else validate_utc_datetime(created_at, "created_at")
        )
        self._updated_at = (
            self._created_at
            if updated_at is None
            else validate_utc_datetime(updated_at, "updated_at")
        )

    @property
    def sku(self) -> str:
        return self._sku

    @property
    def name(self) -> str:
        return self._name

    @name.setter
    def name(self, value: str) -> None:
        self._name = validate_non_empty_str(value, "name", max_length=120)
        self._touch()

    @property
    def category(self) -> str:
        return self._category

    @category.setter
    def category(self, value: str) -> None:
        self._category = validate_non_empty_str(value, "category", max_length=60)
        self._touch()

    @property
    def unit_price(self) -> Decimal:
        return self._unit_price

    @unit_price.setter
    def unit_price(self, value: Decimal | int | str) -> None:
        self._unit_price = validate_decimal(value, "unit_price", allow_zero=True)
        self._touch()

    @property
    def quantity(self) -> int:
        return self._quantity

    @property
    def reorder_level(self) -> int:
        return self._reorder_level

    @reorder_level.setter
    def reorder_level(self, value: int) -> None:
        self._reorder_level = validate_non_negative_int(value, "reorder_level")
        self._touch()

    @property
    def created_at(self) -> datetime:
        return self._created_at

    @property
    def updated_at(self) -> datetime:
        return self._updated_at

    @property
    @abstractmethod
    def product_type(self) -> str:
        """Canonical type discriminator used for display and persistence."""

    @abstractmethod
    def calculate_handling_cost(self) -> Decimal:
        """Return the estimated handling/fulfillment cost for current stock."""

    @abstractmethod
    def get_extra_attributes(self) -> dict[str, str | None]:
        """Return subtype-specific attributes serialized as string/None values."""

    def calculate_inventory_value(self, as_of: date | None = None) -> Decimal:
        """Return total monetary value of current stock."""
        _ = as_of
        return (self._unit_price * self._quantity).quantize(
            MONEY_QUANT,
            rounding=ROUND_HALF_UP,
        )

    def is_low_stock(self) -> bool:
        """Return True when current stock is at or below the reorder level."""
        return self._quantity <= self._reorder_level

    def add_stock(self, amount: int) -> None:
        """Increase available stock by a strictly positive integer amount."""
        validated = validate_positive_stock_amount(amount, self._sku)
        self._quantity += validated
        self._touch()

    def remove_stock(self, amount: int, as_of: date | None = None) -> None:
        """Decrease available stock by a strictly positive integer amount."""
        _ = as_of
        validated = validate_positive_stock_amount(amount, self._sku)
        if validated > self._quantity:
            raise InsufficientStockError(
                sku=self._sku,
                requested=validated,
                available=self._quantity,
            )
        self._quantity -= validated
        self._touch()

    def _get_updatable_fields(self) -> dict[str, Callable[[Any], Any]]:
        """Return mapping of mutable field names to their validator functions."""
        return {
            "name": lambda v: validate_non_empty_str(v, "name", max_length=120),
            "category": lambda v: validate_non_empty_str(v, "category", max_length=60),
            "unit_price": lambda v: validate_decimal(v, "unit_price", allow_zero=True),
            "reorder_level": lambda v: validate_non_negative_int(v, "reorder_level"),
        }

    def update_details(self, **updates: Any) -> None:
        """Atomically validate and apply multiple mutable field updates."""
        if not updates:
            return

        allowed = self._get_updatable_fields()
        staged: dict[str, Any] = {}
        for field_name, raw_value in updates.items():
            if field_name not in allowed:
                raise InvalidProductError(
                    f"Field '{field_name}' cannot be updated for {self.product_type} product.",
                    field=field_name,
                )
            staged[field_name] = allowed[field_name](raw_value)

        for field_name, validated_value in staged.items():
            setattr(self, f"_{field_name}", validated_value)
        self._touch()

    def get_summary(self, as_of: date | None = None) -> str:
        """Return a concise human-readable summary of the product."""
        status = " [LOW STOCK]" if self.is_low_stock() else ""
        value = self.calculate_inventory_value(as_of=as_of)
        return (
            f"[{self.product_type.upper()}] {self._sku} | {self._name} "
            f"({self._category}) | Price: ${self._unit_price:.2f} | "
            f"Qty: {self._quantity} | Value: ${value:.2f}{status}"
        )

    def clone(self) -> Product:
        """Return an independent copy of this product instance."""
        return copy.deepcopy(self)

    def _touch(self) -> None:
        self._updated_at = utc_now()

    def __eq__(self, other: object) -> bool:
        if type(self) is not type(other):
            return False
        return (
            self._sku == other._sku
            and self._name == other._name
            and self._category == other._category
            and self._unit_price == other._unit_price
            and self._quantity == other._quantity
            and self._reorder_level == other._reorder_level
            and self._created_at == other._created_at
            and self._updated_at == other._updated_at
            and self.get_extra_attributes() == other.get_extra_attributes()
        )

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(sku={self._sku!r}, name={self._name!r}, "
            f"category={self._category!r}, unit_price={self._unit_price!r}, "
            f"quantity={self._quantity!r})"
        )
