"""JSON file repository implementation."""

from __future__ import annotations

import json
from typing import Any

from inventory_engine.exceptions import JSONStorageError
from inventory_engine.repositories.file_repo import FileProductRepository

JSON_SCHEMA_VERSION = "1.0"


class JsonProductRepository(FileProductRepository):
    """Persists products in a versioned JSON envelope."""

    def _create_storage_error(
        self,
        message: str,
        record_index: int | None = None,
    ) -> JSONStorageError:
        return JSONStorageError(
            path=self._file_path,
            message=message,
            record_index=record_index,
        )

    def _load_records(self) -> list[dict[str, Any]]:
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

        products = payload["products"]
        if not isinstance(products, list):
            raise JSONStorageError(
                self._file_path,
                f"Field 'products' in '{self._file_path}' must be a list.",
            )
        return products

    def _save_records(self, records: list[dict[str, Any]]) -> None:
        payload = {
            "schema_version": JSON_SCHEMA_VERSION,
            "products": records,
        }
        content = json.dumps(payload, indent=2, ensure_ascii=False)
        self._atomic_write(content)
