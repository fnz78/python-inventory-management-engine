"""CSV file repository implementation."""

from __future__ import annotations

import csv
import io
from typing import Any

from inventory_engine.exceptions import CSVStorageError
from inventory_engine.repositories.file_repo import FileProductRepository

CSV_COLUMNS = (
    "product_type",
    "sku",
    "name",
    "category",
    "unit_price",
    "quantity",
    "reorder_level",
    "weight_kg",
    "expiry_date",
    "download_url",
    "file_size_mb",
    "created_at",
    "updated_at",
)


class CsvProductRepository(FileProductRepository):
    """Persists polymorphic products using a fixed single-table CSV header."""

    def _create_storage_error(
        self,
        message: str,
        record_index: int | None = None,
    ) -> CSVStorageError:
        return CSVStorageError(
            path=self._file_path,
            message=message,
            record_index=record_index,
        )

    def _load_records(self) -> list[dict[str, Any]]:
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
                records: list[dict[str, Any]] = []
                for row in reader:
                    normalized = {
                        key: (None if value == "" else value)
                        for key, value in row.items()
                        if key is not None
                    }
                    records.append(normalized)
                return records
        except (OSError, csv.Error) as exc:
            raise CSVStorageError(
                self._file_path,
                f"Failed to read CSV file '{self._file_path}': {exc}",
            ) from exc

    def _save_records(self, records: list[dict[str, Any]]) -> None:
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
        self._atomic_write(buffer.getvalue())
