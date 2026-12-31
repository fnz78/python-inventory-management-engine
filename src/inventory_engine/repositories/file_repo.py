"""Template Method base class for file-backed product repositories."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from pathlib import Path
from typing import Any

from inventory_engine.exceptions import (
    DuplicateProductError,
    PersistenceError,
    ProductNotFoundError,
)
from inventory_engine.models.base import Product, normalize_sku
from inventory_engine.repositories.base import ProductRepository
from inventory_engine.repositories.serializers import ProductSerializer


def atomic_write_text(
    file_path: Path,
    content: str,
    error_factory: Callable[[str], PersistenceError],
) -> None:
    """Write text to a sibling temporary file and atomically replace target."""
    tmp_path = file_path.with_suffix(f"{file_path.suffix}.tmp")
    try:
        file_path.parent.mkdir(parents=True, exist_ok=True)
        with tmp_path.open("w", encoding="utf-8", newline="") as handle:
            handle.write(content)
            handle.flush()
        tmp_path.replace(file_path)
    except OSError as exc:
        message = f"Failed to write inventory file '{file_path}': {exc}"
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError as cleanup_exc:
                message = (
                    f"{message} (additionally failed to remove temporary file "
                    f"'{tmp_path}': {cleanup_exc})"
                )
                raise error_factory(message) from cleanup_exc
        raise error_factory(message) from exc


class FileProductRepository(ProductRepository, ABC):
    """Provides shared caching, CRUD semantics, rollback, and atomic writes."""

    def __init__(
        self,
        file_path: str | Path,
        serializer: ProductSerializer | None = None,
    ) -> None:
        self._file_path = Path(file_path)
        self._serializer = serializer or ProductSerializer()
        self._items: dict[str, Product] = {}
        self.reload()

    @property
    def file_path(self) -> Path:
        """Path of the backing storage file."""
        return self._file_path

    def reload(self) -> None:
        """Reload all products from disk, treating a missing file as empty."""
        if not self._file_path.exists():
            self._items = {}
            return

        records = self._load_records()
        loaded: dict[str, Product] = {}
        for idx, record in enumerate(records):
            try:
                product = self._serializer.from_dict(record, record_index=idx)
            except PersistenceError as exc:
                raise self._create_storage_error(
                    f"Failed to deserialize record {idx} in '{self._file_path}': {exc.message}",
                    record_index=idx,
                ) from exc
            if product.sku in loaded:
                raise self._create_storage_error(
                    f"Duplicate SKU '{product.sku}' found in '{self._file_path}'.",
                    record_index=idx,
                )
            loaded[product.sku] = product
        self._items = loaded

    def add(self, product: Product) -> None:
        sku = product.sku
        if sku in self._items:
            raise DuplicateProductError(sku)
        candidate = dict(self._items)
        candidate[sku] = product.clone()
        self._commit(candidate)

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
        candidate = dict(self._items)
        candidate[sku] = product.clone()
        self._commit(candidate)

    def delete(self, sku: str) -> None:
        normalized = normalize_sku(sku)
        if normalized not in self._items:
            raise ProductNotFoundError(normalized)
        candidate = dict(self._items)
        del candidate[normalized]
        self._commit(candidate)

    def exists(self, sku: str) -> bool:
        return normalize_sku(sku) in self._items

    def _commit(self, candidate: dict[str, Product]) -> None:
        records = [self._serializer.to_dict(item) for item in candidate.values()]
        self._save_records(records)
        self._items = candidate

    def _atomic_write(self, content: str) -> None:
        """Write content to a sibling temp file and atomically replace target."""
        atomic_write_text(self._file_path, content, self._create_storage_error)

    @abstractmethod
    def _create_storage_error(
        self,
        message: str,
        record_index: int | None = None,
    ) -> PersistenceError:
        """Instantiate the format-specific PersistenceError subclass."""

    @abstractmethod
    def _load_records(self) -> list[dict[str, Any]]:
        """Read raw product dictionaries from the backing file."""

    @abstractmethod
    def _save_records(self, records: list[dict[str, Any]]) -> None:
        """Serialize and atomically write product dictionaries to the backing file."""
