"""In-memory repository implementation ideal for fast, isolated unit tests."""

from __future__ import annotations

from inventory_engine.exceptions import DuplicateProductError, ProductNotFoundError
from inventory_engine.models.base import Product, normalize_sku
from inventory_engine.repositories.base import ProductRepository


class InMemoryProductRepository(ProductRepository):
    """Stores defensive copies of products in an internal dictionary."""

    def __init__(self, initial_products: list[Product] | None = None) -> None:
        self._items: dict[str, Product] = {}
        if initial_products:
            for product in initial_products:
                self.add(product)

    def add(self, product: Product) -> None:
        sku = product.sku
        if sku in self._items:
            raise DuplicateProductError(sku)
        self._items[sku] = product.clone()

    def get(self, sku: str) -> Product:
        normalized = normalize_sku(sku)
        product = self._items.get(normalized)
        if product is None:
            raise ProductNotFoundError(normalized)
        return product.clone()

    def list_all(self) -> list[Product]:
        return [product.clone() for product in self._items.values()]

    def update(self, product: Product) -> None:
        sku = product.sku
        if sku not in self._items:
            raise ProductNotFoundError(sku)
        self._items[sku] = product.clone()

    def delete(self, sku: str) -> None:
        normalized = normalize_sku(sku)
        if normalized not in self._items:
            raise ProductNotFoundError(normalized)
        del self._items[normalized]

    def exists(self, sku: str) -> bool:
        return normalize_sku(sku) in self._items
