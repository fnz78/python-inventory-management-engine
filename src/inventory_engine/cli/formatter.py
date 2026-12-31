"""Pure formatting helpers for terminal output."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from inventory_engine.models.base import Product
from inventory_engine.models.digital import DigitalProduct
from inventory_engine.models.perishable import PerishableProduct
from inventory_engine.models.physical import PhysicalProduct


def format_currency(amount: Decimal) -> str:
    """Format a Decimal monetary amount as USD-style string."""
    return f"${amount:,.2f}"


def format_product_detail(product: Product, as_of: date | None = None) -> str:
    """Render a multi-line detail view for a single product."""
    lines = [
        f"SKU:            {product.sku}",
        f"Type:           {product.product_type}",
        f"Name:           {product.name}",
        f"Category:       {product.category}",
        f"Unit Price:     {format_currency(product.unit_price)}",
        f"Quantity:       {product.quantity} (reorder <= {product.reorder_level})",
        f"Low Stock:      {'Yes' if product.is_low_stock() else 'No'}",
        f"Value:          {format_currency(product.calculate_inventory_value(as_of=as_of))}",
        f"Handling Cost:  {format_currency(product.calculate_handling_cost())}",
    ]
    if isinstance(product, PhysicalProduct):
        lines.append(f"Weight (kg):    {product.weight_kg}")
    if isinstance(product, PerishableProduct):
        status = "EXPIRED" if product.is_expired(as_of=as_of) else "Fresh"
        lines.append(f"Expiry Date:    {product.expiry_date.isoformat()} ({status})")
    if isinstance(product, DigitalProduct):
        lines.append(f"Download URL:   {product.download_url}")
        lines.append(f"File Size (MB): {product.file_size_mb}")
    lines.append(f"Created (UTC):  {product.created_at.isoformat()}")
    lines.append(f"Updated (UTC):  {product.updated_at.isoformat()}")
    return "\n".join(lines)


def format_product_table(products: list[Product], as_of: date | None = None) -> str:
    """Render a list of products as an aligned terminal summary."""
    if not products:
        return "No products found."
    header = (
        f"{'SKU':<14} {'TYPE':<11} {'NAME':<24} {'CATEGORY':<14} "
        f"{'PRICE':>10} {'QTY':>6} {'VALUE':>12}  STATUS"
    )
    divider = "-" * len(header)
    rows = [header, divider]
    for product in products:
        flags: list[str] = []
        if product.is_low_stock():
            flags.append("LOW")
        if isinstance(product, PerishableProduct) and product.is_expired(as_of=as_of):
            flags.append("EXPIRED")
        status = ", ".join(flags) if flags else "OK"
        name = product.name if len(product.name) <= 23 else f"{product.name[:20]}..."
        category = (
            product.category
            if len(product.category) <= 13
            else f"{product.category[:10]}..."
        )
        rows.append(
            f"{product.sku:<14} {product.product_type:<11} {name:<24} {category:<14} "
            f"{format_currency(product.unit_price):>10} {product.quantity:>6} "
            f"{format_currency(product.calculate_inventory_value(as_of=as_of)):>12}  {status}"
        )
    return "\n".join(rows)


def format_valuation_summary(
    *,
    product_count: int,
    low_stock_count: int,
    expired_count: int,
    total_value: Decimal,
    total_handling_cost: Decimal,
) -> str:
    """Render an inventory-wide valuation and health summary."""
    return "\n".join(
        [
            "=== Inventory Summary ===",
            f"Total Products:       {product_count}",
            f"Low-Stock Alerts:     {low_stock_count}",
            f"Expired Products:     {expired_count}",
            f"Total Value:          {format_currency(total_value)}",
            f"Total Handling Cost:  {format_currency(total_handling_cost)}",
        ]
    )
