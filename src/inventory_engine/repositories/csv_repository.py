"""CSV repository implementation following the BaseRepository save/load interface."""

from __future__ import annotations

import csv
import io
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from inventory_engine.exceptions import (
    CSVStorageError,
    DuplicateProductError,
    PersistenceError,
)
from inventory_engine.models.base import Product
from inventory_engine.repositories.base_repository import BaseRepository
from inventory_engine.repositories.csv_repo import CSV_COLUMNS
from inventory_engine.repositories.file_repo import atomic_write_text
from inventory_engine.repositories.serializers import ProductSerializer


class CSVRepository(BaseRepository):
    """Saves and loads polymorphic products using a fixed-header CSV file."""

    def __init__(
        self,
        file_path: str | Path,
        serializer: ProductSerializer | None = None,
    ) -> None:
        super().__init__(file_path)
        self._serializer = serializer or ProductSerializer()

    def save(self, products: Sequence[Product]) -> None:
        """Atomically serialize and write products to CSV, preserving subclasses."""
        seen_skus: set[str] = set()
        records: list[dict[str, Any]] = []
        for idx, product in enumerate(products):
            try:
                record = self._serializer.to_dict(product)
            except PersistenceError as exc:
                raise CSVStorageError(
                    path=self._file_path,
                    message=f"Failed to serialize record {idx} for '{self._file_path}': {exc.message}",
                    record_index=idx,
                ) from exc
            sku = product.sku
            if sku in seen_skus:
                raise DuplicateProductError(sku)
            seen_skus.add(sku)
            records.append(record)

        buffer = io.StringIO(newline="")
        try:
            writer = csv.DictWriter(
                buffer,
                fieldnames=CSV_COLUMNS,
                extrasaction="ignore",
            )
            writer.writeheader()
            for record in records:
                row = {
                    col: ("" if record.get(col) is None else record[col])
                    for col in CSV_COLUMNS
                }
                writer.writerow(row)
        except csv.Error as exc:
            raise CSVStorageError(
                self._file_path,
                f"Failed to serialize CSV file '{self._file_path}': {exc}",
            ) from exc

        atomic_write_text(
            self._file_path,
            buffer.getvalue(),
            lambda msg: CSVStorageError(path=self._file_path, message=msg),
        )

    def load(self) -> list[Product]:
        """Load products from CSV, returning [] if the file does not exist."""
        if not self._file_path.exists():
            return []

        try:
            with self._file_path.open("r", encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                if reader.fieldnames is None:
                    raise CSVStorageError(
                        self._file_path,
                        f"CSV file '{self._file_path}' is missing a header row.",
                    )
                missing_cols = [
                    col for col in CSV_COLUMNS if col not in reader.fieldnames
                ]
                if missing_cols:
                    raise CSVStorageError(
                        self._file_path,
                        f"CSV file '{self._file_path}' is missing column(s): {', '.join(missing_cols)}.",
                    )
                raw_records = [
                    {
                        key: (None if value == "" else value)
                        for key, value in row.items()
                        if key is not None
                    }
                    for row in reader
                ]
        except (OSError, csv.Error) as exc:
            raise CSVStorageError(
                self._file_path,
                f"Failed to read CSV file '{self._file_path}': {exc}",
            ) from exc

        loaded: list[Product] = []
        seen_skus: set[str] = set()
        for idx, record in enumerate(raw_records):
            try:
                product = self._serializer.from_dict(record, record_index=idx)
            except PersistenceError as exc:
                raise CSVStorageError(
                    path=self._file_path,
                    message=f"Failed to deserialize record {idx} in '{self._file_path}': {exc.message}",
                    record_index=idx,
                ) from exc
            if product.sku in seen_skus:
                raise CSVStorageError(
                    path=self._file_path,
                    message=f"Duplicate SKU '{product.sku}' found in '{self._file_path}'.",
                    record_index=idx,
                )
            seen_skus.add(product.sku)
            loaded.append(product)
        return loaded
