"""Perishable product model inheriting from PhysicalProduct."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from inventory_engine.exceptions import InvalidProductError
from inventory_engine.models.base import MONEY_QUANT, validate_positive_stock_amount
from inventory_engine.models.physical import PhysicalProduct

COLD_CHAIN_SURCHARGE_RATE = Decimal("0.25")


def validate_expiry_date(value: Any, field: str = "expiry_date") -> date:
    """Validate that value is an exact datetime.date (rejecting datetime)."""
    if isinstance(value, datetime) or not isinstance(value, date):
        raise InvalidProductError(f"{field} must be a date instance.", field=field)
    return value


class PerishableProduct(PhysicalProduct):
    """Represents a physical product with an expiration date."""

    def __init__(
        self,
        sku: str,
        name: str,
        category: str,
        unit_price: Decimal | int | str,
        weight_kg: Decimal | int | str,
        expiry_date: date,
        quantity: int = 0,
        reorder_level: int = 5,
        created_at: datetime | None = None,
        updated_at: datetime | None = None,
    ) -> None:
        super().__init__(
            sku=sku,
            name=name,
            category=category,
            unit_price=unit_price,
            weight_kg=weight_kg,
            quantity=quantity,
            reorder_level=reorder_level,
            created_at=created_at,
            updated_at=updated_at,
        )
        self._expiry_date = validate_expiry_date(expiry_date)

    @property
    def product_type(self) -> str:
        return "perishable"

    @property
    def expiry_date(self) -> date:
        return self._expiry_date

    @expiry_date.setter
    def expiry_date(self, value: date) -> None:
        self._expiry_date = validate_expiry_date(value)
        self._touch()

    def is_expired(self, as_of: date | None = None) -> bool:
        """Return True when expiry_date is strictly before as_of (default today)."""
        reference = date.today() if as_of is None else as_of
        return self._expiry_date < reference

    def calculate_inventory_value(self, as_of: date | None = None) -> Decimal:
        """Expired stock carries zero recoverable inventory value."""
        if self.is_expired(as_of=as_of):
            return Decimal("0.00")
        return super().calculate_inventory_value(as_of=as_of)

    def calculate_handling_cost(self) -> Decimal:
        """Include cold-chain surcharge on top of standard physical handling."""
        base_cost = super().calculate_handling_cost()
        surcharge = (
            self.weight_kg * self.quantity * COLD_CHAIN_SURCHARGE_RATE
        ).quantize(
            MONEY_QUANT,
            rounding=ROUND_HALF_UP,
        )
        return (base_cost + surcharge).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)

    def remove_stock(self, amount: int, as_of: date | None = None) -> None:
        """Prevent removing stock from expired perishable products."""
        validate_positive_stock_amount(amount, self.sku)
        if self.is_expired(as_of=as_of):
            raise InvalidProductError(
                f"Cannot remove stock for expired product '{self.sku}' (expired on {self._expiry_date.isoformat()}).",
                field="expiry_date",
                details={"sku": self.sku, "expiry_date": self._expiry_date.isoformat()},
            )
        super().remove_stock(amount, as_of=as_of)

    def get_extra_attributes(self) -> dict[str, str | None]:
        attrs = super().get_extra_attributes()
        attrs["expiry_date"] = self._expiry_date.isoformat()
        return attrs

    def _get_updatable_fields(self) -> dict[str, Callable[[Any], Any]]:
        fields = super()._get_updatable_fields()
        fields["expiry_date"] = validate_expiry_date
        return fields

    def get_summary(self, as_of: date | None = None) -> str:
        base_summary = super().get_summary(as_of=as_of)
        expired_tag = " [EXPIRED]" if self.is_expired(as_of=as_of) else ""
        return f"{base_summary} | Expires: {self._expiry_date.isoformat()}{expired_tag}"
