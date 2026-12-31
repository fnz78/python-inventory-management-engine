"""Interactive menu-driven command-line interface."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

from inventory_engine.cli.formatter import (
    format_currency,
    format_product_table,
    format_valuation_summary,
)
from inventory_engine.exceptions import InvalidProductError, InventoryError
from inventory_engine.models import (
    DigitalProduct,
    PerishableProduct,
    PhysicalProduct,
    Product,
)
from inventory_engine.repositories import BaseRepository, CSVRepository, JSONRepository
from inventory_engine.services import InventoryService

MENU_TEXT = """
=====================================
     PYTHON INVENTORY ENGINE
=====================================

1. Add Product
2. View Products
3. Search Product
4. Update Product
5. Delete Product
6. Add Stock
7. Remove Stock
8. Calculate Inventory Value
9. Save Data
10. Exit
"""


def _parse_int_input(raw: str, field: str) -> int:
    cleaned = raw.strip()
    if cleaned and (
        cleaned.isdigit() or (cleaned.startswith("-") and cleaned[1:].isdigit())
    ):
        return int(cleaned)
    raise InvalidProductError(f"{field} must be a whole integer.", field=field)


def _parse_date_input(raw: str, field: str = "expiry_date") -> date:
    cleaned = raw.strip()
    try:
        return date.fromisoformat(cleaned)
    except ValueError as exc:
        raise InvalidProductError(
            f"{field} must be in YYYY-MM-DD format.",
            field=field,
        ) from exc


def _build_storage_repository(fmt: str, file_path: Path) -> BaseRepository:
    normalized = fmt.strip().lower()
    if normalized == "json":
        return JSONRepository(file_path)
    if normalized == "csv":
        return CSVRepository(file_path)
    raise InventoryError(
        "Storage format must be 'json' or 'csv'.",
        details={"field": "format", "value": fmt},
    )


class InventoryCLI:
    """Handles terminal interaction while delegating all logic to InventoryService."""

    def __init__(
        self,
        service: InventoryService,
        input_fn: Callable[[str], str] | None = None,
        output_fn: Callable[[str], None] | None = None,
    ) -> None:
        self._service = service
        self._input = input if input_fn is None else input_fn
        self._output = print if output_fn is None else output_fn

    def run(self) -> None:
        """Start the interactive menu loop until user exits."""
        handlers: dict[str, Callable[[], None]] = {
            "1": self._handle_add_product,
            "2": self._handle_view_products,
            "3": self._handle_search_products,
            "4": self._handle_update_product,
            "5": self._handle_delete_product,
            "6": self._handle_add_stock,
            "7": self._handle_remove_stock,
            "8": self._handle_calculate_value,
            "9": self._handle_save_data,
        }

        while True:
            self._output(MENU_TEXT)
            try:
                choice = self._input("Enter your choice: ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                self._output("\nExiting Python Inventory Engine. Goodbye!")
                return

            if choice in {"10", "q", "quit", "exit"}:
                self._output("Goodbye!")
                return

            handler = handlers.get(choice)
            if handler is None:
                self._output(f"[Error] Invalid choice '{choice}'. Please enter 1-10.")
                continue

            try:
                handler()
            except InventoryError as exc:
                self._output(f"[Error] {exc.message}")
            except (EOFError, KeyboardInterrupt):
                self._output("\nOperation cancelled. Goodbye!")
                return

    def _prompt_product(self) -> Product:
        product_type = (
            self._input("Product type (physical/perishable/digital): ").strip().lower()
        )
        if product_type not in {"physical", "perishable", "digital"}:
            raise InvalidProductError(
                f"Unknown product type '{product_type}'. Choose physical, perishable, or digital.",
                field="product_type",
            )

        sku = self._input("SKU: ")
        name = self._input("Name: ")
        category = self._input("Category: ")
        unit_price = self._input("Unit price: ")
        quantity = _parse_int_input(self._input("Initial quantity: "), "quantity")
        reorder_raw = self._input("Reorder level [5]: ").strip()
        reorder_level = (
            _parse_int_input(reorder_raw, "reorder_level") if reorder_raw else 5
        )

        if product_type == "physical":
            weight_kg = self._input("Weight (kg): ")
            return PhysicalProduct(
                sku=sku,
                name=name,
                category=category,
                unit_price=unit_price,
                weight_kg=weight_kg,
                quantity=quantity,
                reorder_level=reorder_level,
            )

        if product_type == "perishable":
            weight_kg = self._input("Weight (kg): ")
            expiry_date = _parse_date_input(self._input("Expiry date (YYYY-MM-DD): "))
            return PerishableProduct(
                sku=sku,
                name=name,
                category=category,
                unit_price=unit_price,
                weight_kg=weight_kg,
                expiry_date=expiry_date,
                quantity=quantity,
                reorder_level=reorder_level,
            )

        download_url = self._input("Download URL (http/https): ")
        file_size_mb = self._input("File size (MB): ")
        return DigitalProduct(
            sku=sku,
            name=name,
            category=category,
            unit_price=unit_price,
            download_url=download_url,
            file_size_mb=file_size_mb,
            quantity=quantity,
            reorder_level=reorder_level,
        )

    def _handle_add_product(self) -> None:
        product = self._prompt_product()
        saved = self._service.add_product(product)
        self._output(f"[Success] Added product '{saved.sku}' ({saved.name}).")

    def _handle_view_products(self) -> None:
        products = self._service.get_all_products()
        self._output(format_product_table(products))

    def _handle_search_products(self) -> None:
        query = self._input("Enter product name or SKU to search: ").strip()
        if not query:
            raise InventoryError(
                "Search query cannot be empty.",
                details={"field": "query"},
            )
        matches = self._service.search_products(query)
        if not matches:
            self._output(f"No products matched '{query}'.")
            return
        self._output(format_product_table(matches))

    def _handle_update_product(self) -> None:
        sku = self._input("Enter SKU to update: ")
        current = self._service.get_product(sku)
        self._output("Leave any field blank to keep its current value.")

        updates: dict[str, Any] = {}
        name = self._input(f"Name [{current.name}]: ").strip()
        if name:
            updates["name"] = name
        category = self._input(f"Category [{current.category}]: ").strip()
        if category:
            updates["category"] = category
        price = self._input(f"Unit price [{current.unit_price}]: ").strip()
        if price:
            updates["unit_price"] = price
        reorder = self._input(f"Reorder level [{current.reorder_level}]: ").strip()
        if reorder:
            updates["reorder_level"] = _parse_int_input(reorder, "reorder_level")

        if isinstance(current, PhysicalProduct):
            weight = self._input(f"Weight kg [{current.weight_kg}]: ").strip()
            if weight:
                updates["weight_kg"] = weight
        if isinstance(current, PerishableProduct):
            expiry = self._input(
                f"Expiry date [{current.expiry_date.isoformat()}]: "
            ).strip()
            if expiry:
                updates["expiry_date"] = _parse_date_input(expiry)
        if isinstance(current, DigitalProduct):
            url = self._input(f"Download URL [{current.download_url}]: ").strip()
            if url:
                updates["download_url"] = url
            size = self._input(f"File size MB [{current.file_size_mb}]: ").strip()
            if size:
                updates["file_size_mb"] = size

        if not updates:
            self._output("No changes provided.")
            return

        updated = self._service.update_product(current.sku, **updates)
        self._output(f"[Success] Updated product '{updated.sku}'.")

    def _handle_delete_product(self) -> None:
        sku = self._input("Enter SKU to delete: ")
        confirm = (
            self._input(f"Confirm delete '{sku.strip().upper()}'? (y/N): ")
            .strip()
            .lower()
        )
        if confirm != "y":
            self._output("Deletion cancelled.")
            return
        self._service.delete_product(sku)
        self._output(f"[Success] Deleted product '{sku.strip().upper()}'.")

    def _handle_add_stock(self) -> None:
        sku = self._input("Enter SKU: ")
        amount = _parse_int_input(self._input("Quantity to add: "), "amount")
        updated = self._service.add_stock(sku, amount)
        self._output(
            f"[Success] Added {amount} unit(s) to '{updated.sku}'. "
            f"New quantity: {updated.quantity}."
        )

    def _handle_remove_stock(self) -> None:
        sku = self._input("Enter SKU: ")
        amount = _parse_int_input(self._input("Quantity to remove: "), "amount")
        updated = self._service.remove_stock(sku, amount)
        message = (
            f"[Success] Removed {amount} unit(s) from '{updated.sku}'. "
            f"New quantity: {updated.quantity}."
        )
        if updated.is_low_stock():
            message += " [WARNING: Low stock]"
        self._output(message)

    def _handle_calculate_value(self) -> None:
        products = self._service.get_all_products()
        total_value = self._service.get_total_inventory_value()
        summary = format_valuation_summary(
            product_count=len(products),
            low_stock_count=len(self._service.get_low_stock_products()),
            expired_count=len(self._service.get_expired_products()),
            total_value=total_value,
            total_handling_cost=self._service.calculate_total_handling_cost(),
        )
        self._output(summary)
        self._output(f"Total Inventory Value: {format_currency(total_value)}")

    def _handle_save_data(self) -> None:
        fmt = self._input("Select storage format (json/csv): ").strip().lower()
        if fmt not in {"json", "csv"}:
            raise InventoryError(
                "Storage format must be 'json' or 'csv'.",
                details={"field": "format", "value": fmt},
            )
        default_path = Path("data") / f"inventory.{fmt}"
        raw_path = self._input(f"File path [{default_path}]: ").strip()
        target_path = Path(raw_path) if raw_path else default_path
        repository = _build_storage_repository(fmt, target_path)
        products = self._service.get_all_products()
        repository.save(products)
        self._output(
            f"[Success] Saved {len(products)} product(s) to '{target_path}' ({fmt.upper()})."
        )
