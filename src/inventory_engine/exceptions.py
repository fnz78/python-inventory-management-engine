"""Custom exception hierarchy for the inventory management engine.

Hierarchy:
    InventoryError
    ├── InvalidProductError
    ├── ProductNotFoundError
    ├── InsufficientStockError
    ├── DuplicateProductError
    └── PersistenceError
        ├── JSONStorageError
        └── CSVStorageError
"""

from __future__ import annotations

from pathlib import Path
from typing import Any


class InventoryError(Exception):
    """Base exception for all inventory management domain and application errors."""

    def __init__(
        self,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.details: dict[str, Any] = dict(details) if details else {}


class InvalidProductError(InventoryError):
    """Raised when product data, attributes, or stock operations are invalid."""

    def __init__(
        self,
        message: str,
        field: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        combined = dict(details) if details else {}
        if field is not None:
            combined.setdefault("field", field)
        super().__init__(message, details=combined)
        self.field = field


class ProductNotFoundError(InventoryError):
    """Raised when a product with the requested SKU cannot be found."""

    def __init__(self, sku: str, message: str | None = None) -> None:
        error_message = message or f"Product with SKU '{sku}' was not found."
        super().__init__(error_message, details={"sku": sku})
        self.sku = sku


class InsufficientStockError(InventoryError):
    """Raised when attempting to remove more stock than is currently available."""

    def __init__(
        self,
        sku: str,
        requested: int,
        available: int,
        message: str | None = None,
    ) -> None:
        error_message = message or (
            f"Insufficient stock for SKU '{sku}': "
            f"requested {requested}, available {available}."
        )
        super().__init__(
            error_message,
            details={"sku": sku, "requested": requested, "available": available},
        )
        self.sku = sku
        self.requested = requested
        self.available = available


class DuplicateProductError(InventoryError):
    """Raised when attempting to add a product with a SKU that already exists."""

    def __init__(self, sku: str, message: str | None = None) -> None:
        error_message = message or f"Product with SKU '{sku}' already exists."
        super().__init__(error_message, details={"sku": sku})
        self.sku = sku


class PersistenceError(InventoryError):
    """Base exception for storage, serialization, and file I/O errors."""

    def __init__(
        self,
        message: str,
        path: Path | None = None,
        record_index: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        combined = dict(details) if details else {}
        if path is not None:
            combined.setdefault("path", str(path))
        if record_index is not None:
            combined.setdefault("record_index", record_index)
        super().__init__(message, details=combined)
        self.path = path
        self.record_index = record_index


class JSONStorageError(PersistenceError):
    """Raised when reading, parsing, or writing JSON inventory storage fails."""

    def __init__(
        self,
        path: Path,
        message: str | None = None,
        record_index: int | None = None,
    ) -> None:
        error_message = message or f"JSON storage operation failed for '{path}'."
        super().__init__(
            error_message,
            path=path,
            record_index=record_index,
        )


class CSVStorageError(PersistenceError):
    """Raised when reading, parsing, or writing CSV inventory storage fails."""

    def __init__(
        self,
        path: Path,
        message: str | None = None,
        record_index: int | None = None,
    ) -> None:
        error_message = message or f"CSV storage operation failed for '{path}'."
        super().__init__(
            error_message,
            path=path,
            record_index=record_index,
        )
