"""JSON repository implementation following the BaseRepository save/load interface."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from inventory_engine.exceptions import (
    DuplicateProductError,
    JSONStorageError,
    PersistenceError,
)
from inventory_engine.models.base import Product
from inventory_engine.repositories.base_repository import BaseRepository
from inventory_engine.repositories.file_repo import atomic_write_text
from inventory_engine.repositories.json_repo import JSON_SCHEMA_VERSION
from inventory_engine.repositories.serializers import ProductSerializer


class JSONRepository(BaseRepository):
    """Saves and loads polymorphic products using a versioned JSON file."""

    def __init__(
        self,
        file_path: str | Path,
        serializer: ProductSerializer | None = None,
    ) -> None:
        super().__init__(file_path)
        self._serializer = serializer or ProductSerializer()

    def save(self, products: Sequence[Product]) -> None:
        """Atomically serialize and write products to JSON, preserving subclasses."""
        seen_skus: set[str] = set()
        records: list[dict[str, Any]] = []
        for idx, product in enumerate(products):
            try:
                record = self._serializer.to_dict(product)
            except PersistenceError as exc:
                raise JSONStorageError(
                    path=self._file_path,
                    message=f"Failed to serialize record {idx} for '{self._file_path}': {exc.message}",
                    record_index=idx,
                ) from exc
            sku = product.sku
            if sku in seen_skus:
                raise DuplicateProductError(sku)
            seen_skus.add(sku)
            records.append(record)

        payload = {
            "schema_version": JSON_SCHEMA_VERSION,
            "products": records,
        }
        content = json.dumps(payload, indent=2, ensure_ascii=False)
        atomic_write_text(
            self._file_path,
            content,
            lambda msg: JSONStorageError(path=self._file_path, message=msg),
        )

    def load(self) -> list[Product]:
        """Load products from JSON, returning [] if the file does not exist."""
        if not self._file_path.exists():
            return []

        try:
            raw_text = self._file_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise JSONStorageError(
                self._file_path,
                f"Failed to read JSON file '{self._file_path}': {exc}",
            ) from exc

        try:
            payload = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise JSONStorageError(
                self._file_path,
                f"Malformed JSON in '{self._file_path}': {exc.msg}",
            ) from exc

        if not isinstance(payload, dict) or "products" not in payload:
            raise JSONStorageError(
                self._file_path,
                f"JSON file '{self._file_path}' must be an object containing a 'products' list.",
            )

        raw_products = payload["products"]
        if not isinstance(raw_products, list):
            raise JSONStorageError(
                self._file_path,
                f"Field 'products' in '{self._file_path}' must be a list.",
            )

        loaded: list[Product] = []
        seen_skus: set[str] = set()
        for idx, record in enumerate(raw_products):
            try:
                product = self._serializer.from_dict(record, record_index=idx)
            except PersistenceError as exc:
                raise JSONStorageError(
                    path=self._file_path,
                    message=f"Failed to deserialize record {idx} in '{self._file_path}': {exc.message}",
                    record_index=idx,
                ) from exc
            if product.sku in seen_skus:
                raise JSONStorageError(
                    path=self._file_path,
                    message=f"Duplicate SKU '{product.sku}' found in '{self._file_path}'.",
                    record_index=idx,
                )
            seen_skus.add(product.sku)
            loaded.append(product)
        return loaded
