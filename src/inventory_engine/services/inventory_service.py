"""Application service layer orchestrating inventory business operations."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from inventory_engine.exceptions import DuplicateProductError
from inventory_engine.models.base import Product
from inventory_engine.models.perishable import PerishableProduct
from inventory_engine.repositories.base import ProductRepository


class InventoryService:
    """Coordinates product CRUD, stock mutations, queries, and cross-repo transfers."""

    def __init__(self, repository: ProductRepository) -> None:
        self._repository = repository

    @property
    def repository(self) -> ProductRepository:
        """Expose the configured repository abstraction."""
        return self._repository

    def add_product(self, product: Product) -> Product:
        """Add a new product after enforcing SKU uniqueness."""
        if self._repository.exists(product.sku):
            raise DuplicateProductError(product.sku)
        self._repository.add(product)
        return self._repository.get(product.sku)

    def get_product(self, sku: str) -> Product:
        """Fetch a single product by SKU."""
        return self._repository.get(sku)

    def get_all_products(self) -> list[Product]:
        """Return all products in the inventory sorted by SKU."""
        return sorted(self._repository.list_all(), key=lambda item: item.sku)

    def search_products(self, query: str) -> list[Product]:
        """Search products case-insensitively by name or SKU."""
        needle = query.strip().lower()
        if not needle:
            return []
        return sorted(
            (
                product
                for product in self._repository.list_all()
                if needle in product.name.lower() or needle in product.sku.lower()
            ),
            key=lambda item: item.sku,
        )

    def list_products(
        self,
        *,
        category: str | None = None,
        product_type: str | None = None,
        search_query: str | None = None,
    ) -> list[Product]:
        """Return products sorted by SKU, optionally filtered."""
        products = self._repository.list_all()

        if category is not None and category.strip():
            target_category = category.strip().lower()
            products = [p for p in products if p.category.lower() == target_category]

        if product_type is not None and product_type.strip():
            target_type = product_type.strip().lower()
            products = [p for p in products if p.product_type.lower() == target_type]

        if search_query is not None and search_query.strip():
            needle = search_query.strip().lower()
            products = [
                p
                for p in products
                if needle in p.name.lower() or needle in p.sku.lower()
            ]

        return sorted(products, key=lambda item: item.sku)

    def update_product(self, sku: str, **updates: Any) -> Product:
        """Atomically update mutable product attributes and persist the result."""
        product = self._repository.get(sku)
        product.update_details(**updates)
        self._repository.update(product)
        return self._repository.get(product.sku)

    def delete_product(self, sku: str) -> None:
        """Permanently remove a product by SKU."""
        self._repository.delete(sku)

    def add_stock(self, sku: str, amount: int) -> Product:
        """Increase stock for a product and persist the updated state."""
        product = self._repository.get(sku)
        product.add_stock(amount)
        self._repository.update(product)
        return self._repository.get(product.sku)

    def remove_stock(
        self,
        sku: str,
        amount: int,
        as_of: date | None = None,
    ) -> Product:
        """Decrease stock for a product (enforcing domain rules) and persist."""
        product = self._repository.get(sku)
        product.remove_stock(amount, as_of=as_of)
        self._repository.update(product)
        return self._repository.get(product.sku)

    def get_low_stock_products(self) -> list[Product]:
        """Return all products whose quantity is at or below reorder_level."""
        return sorted(
            (p for p in self._repository.list_all() if p.is_low_stock()),
            key=lambda item: item.sku,
        )

    def get_expired_products(
        self, as_of: date | None = None
    ) -> list[PerishableProduct]:
        """Return all perishable products that are expired as of the given date."""
        return sorted(
            (
                p
                for p in self._repository.list_all()
                if isinstance(p, PerishableProduct) and p.is_expired(as_of=as_of)
            ),
            key=lambda item: item.sku,
        )

    def get_total_inventory_value(self, as_of: date | None = None) -> Decimal:
        """Compute total recoverable inventory value across all product subclasses."""
        return sum(
            (
                p.calculate_inventory_value(as_of=as_of)
                for p in self._repository.list_all()
            ),
            Decimal("0.00"),
        )

    def calculate_total_value(self, as_of: date | None = None) -> Decimal:
        """Alias for get_total_inventory_value()."""
        return self.get_total_inventory_value(as_of=as_of)

    def calculate_total_handling_cost(self) -> Decimal:
        """Compute total fulfillment/handling cost across all products."""
        return sum(
            (p.calculate_handling_cost() for p in self._repository.list_all()),
            Decimal("0.00"),
        )

    def export_to(
        self,
        target_repo: ProductRepository,
        *,
        overwrite: bool = False,
    ) -> int:
        """Copy all products from this service's repository into target_repo."""
        transferred = 0
        for product in self.list_products():
            if target_repo.exists(product.sku):
                if not overwrite:
                    raise DuplicateProductError(product.sku)
                target_repo.update(product)
            else:
                target_repo.add(product)
            transferred += 1
        return transferred

    def import_from(
        self,
        source_repo: ProductRepository,
        *,
        overwrite: bool = False,
    ) -> int:
        """Copy all products from source_repo into this service's repository."""
        imported = 0
        for product in sorted(source_repo.list_all(), key=lambda item: item.sku):
            if self._repository.exists(product.sku):
                if not overwrite:
                    raise DuplicateProductError(product.sku)
                self._repository.update(product)
            else:
                self._repository.add(product)
            imported += 1
        return imported
