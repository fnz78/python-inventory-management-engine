"""Abstract repository contract for product persistence."""

from __future__ import annotations

from abc import ABC, abstractmethod

from inventory_engine.models.base import Product


class ProductRepository(ABC):
    """Defines storage operations for persisting and retrieving products."""

    @abstractmethod
    def add(self, product: Product) -> None:
        """Persist a new product. Raises DuplicateProductError if SKU exists."""

    @abstractmethod
    def get(self, sku: str) -> Product:
        """Retrieve a product by SKU. Raises ProductNotFoundError if missing."""

    @abstractmethod
    def list_all(self) -> list[Product]:
        """Return all stored products."""

    @abstractmethod
    def update(self, product: Product) -> None:
        """Replace an existing product record. Raises ProductNotFoundError if missing."""

    @abstractmethod
    def delete(self, sku: str) -> None:
        """Remove a product by SKU. Raises ProductNotFoundError if missing."""

    @abstractmethod
    def exists(self, sku: str) -> bool:
        """Return True if a product with the given SKU exists in storage."""
