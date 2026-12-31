"""Digital (intangible/licensed) product model."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from urllib.parse import urlparse

from inventory_engine.exceptions import InvalidProductError
from inventory_engine.models.base import Product, validate_decimal


def validate_http_url(value: Any, field: str = "download_url") -> str:
    """Validate that value is an HTTP or HTTPS URL with a valid host."""
    if not isinstance(value, str):
        raise InvalidProductError(f"{field} must be a string.", field=field)
    cleaned = value.strip()
    if not cleaned or any(ch.isspace() for ch in cleaned):
        raise InvalidProductError(
            f"{field} must be a valid HTTP/HTTPS URL.", field=field
        )
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise InvalidProductError(
            f"{field} must start with http:// or https:// and include a host.",
            field=field,
        )
    return cleaned


class DigitalProduct(Product):
    """Represents a downloadable/licensed product with zero physical handling cost."""

    def __init__(
        self,
        sku: str,
        name: str,
        category: str,
        unit_price: Decimal | int | str,
        download_url: str,
        file_size_mb: Decimal | int | str,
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
        self._download_url = validate_http_url(download_url)
        self._file_size_mb = validate_decimal(
            file_size_mb, "file_size_mb", allow_zero=False
        )

    @property
    def product_type(self) -> str:
        return "digital"

    @property
    def download_url(self) -> str:
        return self._download_url

    @download_url.setter
    def download_url(self, value: str) -> None:
        self._download_url = validate_http_url(value)
        self._touch()

    @property
    def file_size_mb(self) -> Decimal:
        return self._file_size_mb

    @file_size_mb.setter
    def file_size_mb(self, value: Decimal | int | str) -> None:
        self._file_size_mb = validate_decimal(value, "file_size_mb", allow_zero=False)
        self._touch()

    def calculate_handling_cost(self) -> Decimal:
        """Digital fulfillment carries no physical handling cost."""
        return Decimal("0.00")

    def get_extra_attributes(self) -> dict[str, str | None]:
        return {
            "download_url": self._download_url,
            "file_size_mb": str(self._file_size_mb),
        }

    def _get_updatable_fields(self) -> dict[str, Callable[[Any], Any]]:
        fields = super()._get_updatable_fields()
        fields["download_url"] = validate_http_url
        fields["file_size_mb"] = lambda v: validate_decimal(
            v, "file_size_mb", allow_zero=False
        )
        return fields

    def get_summary(self, as_of: date | None = None) -> str:
        base_summary = super().get_summary(as_of=as_of)
        return f"{base_summary} | Size: {self._file_size_mb:.2f} MB"
