"""Command-line interface package."""

from inventory_engine.cli.app import InventoryCLI
from inventory_engine.cli.formatter import (
    format_currency,
    format_product_detail,
    format_product_table,
    format_valuation_summary,
)

__all__ = [
    "InventoryCLI",
    "format_currency",
    "format_product_detail",
    "format_product_table",
    "format_valuation_summary",
]
