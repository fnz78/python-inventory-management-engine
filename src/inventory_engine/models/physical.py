"""Physical (tangible, weight-bearing) product model."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from inventory_engine.models.base import MONEY_QUANT, Product, validate_decimal

HANDLING_RATE_PER_KG = Decimal("0.50")


class PhysicalProduct(Product):
    """Represents a tangible product with physical weight."""

    def __init__(
        self,
        sku: str,
        name: str,
        category: str,
        unit_price: Decimal | int | str,
        weight_kg: Decimal | int | str,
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
            quantity=quantity,
            reorder_level=reorder_level,
            created_at=created_at,
            updated_at=updated_at,
        )
        self._weight_kg = validate_decimal(weight_kg, "weight_kg", allow_zero=False)

    @property
    def product_type(self) -> str:
        return "physical"

    @property
    def weight_kg(self) -> Decimal:
        return self._weight_kg

    @weight_kg.setter
    def weight_kg(self, value: Decimal | int | str) -> None:
        self._weight_kg = validate_decimal(value, "weight_kg", allow_zero=False)
        self._touch()

    def calculate_handling_cost(self) -> Decimal:
        """Compute handling cost from total weight in stock."""
        return (self._weight_kg * self.quantity * HANDLING_RATE_PER_KG).quantize(
            MONEY_QUANT,
            rounding=ROUND_HALF_UP,
        )

    def get_extra_attributes(self) -> dict[str, str | None]:
        return {"weight_kg": str(self._weight_kg)}

    def _get_updatable_fields(self) -> dict[str, Callable[[Any], Any]]:
        fields = super()._get_updatable_fields()
        fields["weight_kg"] = lambda v: validate_decimal(
            v, "weight_kg", allow_zero=False
        )
        return fields
