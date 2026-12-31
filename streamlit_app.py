"""Deployable Streamlit web UI for Python Inventory Management Engine.

Strictly exposes only the real components and operations implemented in
`inventory_engine`: Product CRUD (Physical, Perishable, Digital), Stock
add/remove, Low-stock & Expiry alerts, Inventory valuation & handling cost,
and JSON/CSV persistence via JSONRepository & CSVRepository.
"""

from __future__ import annotations

import html
import sys
import tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import streamlit as st

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from inventory_engine.cli.formatter import format_currency
from inventory_engine.exceptions import InventoryError
from inventory_engine.models import (
    DigitalProduct,
    PerishableProduct,
    PhysicalProduct,
    Product,
)
from inventory_engine.repositories import (
    CSVRepository,
    InMemoryProductRepository,
    JSONRepository,
)
from inventory_engine.services import InventoryService

CUSTOM_CSS = """
<style>
    .stApp {
        background-color: #F8F8FA;
    }
    .block-container {
        max-width: 1200px;
        padding-top: 2rem;
        padding-bottom: 3rem;
    }
    .inv-header {
        display: flex;
        align-items: center;
        gap: 0.75rem;
        margin-bottom: 0.25rem;
    }
    .inv-icon {
        width: 38px;
        height: 38px;
        border-radius: 10px;
        background: #111827;
        color: #FFFFFF;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        font-size: 1.1rem;
        font-weight: 700;
    }
    .inv-title {
        font-size: 1.65rem;
        font-weight: 800;
        color: #111827;
        letter-spacing: -0.02em;
        margin: 0;
        line-height: 1.2;
    }
    .inv-subtitle {
        font-size: 0.9rem;
        color: #6B7280;
        margin-left: 0.35rem;
        font-weight: 500;
    }
    .kpi-card {
        background: #FFFFFF;
        border: 1px solid #ECEEF2;
        border-radius: 14px;
        padding: 1.25rem 1rem;
        text-align: center;
        box-shadow: 0 1px 3px rgba(17, 24, 39, 0.04);
        margin-bottom: 1rem;
    }
    .kpi-value {
        font-size: 1.85rem;
        font-weight: 800;
        color: #111827;
        letter-spacing: -0.02em;
        line-height: 1.15;
    }
    .kpi-value-accent {
        color: #8B5CF6;
    }
    .kpi-label {
        font-size: 0.72rem;
        font-weight: 600;
        color: #6B7280;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        margin-top: 0.4rem;
    }
    .table-card {
        background: #FFFFFF;
        border: 1px solid #ECEEF2;
        border-radius: 16px;
        padding: 1.15rem 1.25rem;
        box-shadow: 0 1px 3px rgba(17, 24, 39, 0.04);
        overflow-x: auto;
        margin-top: 0.5rem;
        margin-bottom: 1.25rem;
    }
    .table-card-header {
        font-size: 1.05rem;
        font-weight: 700;
        color: #111827;
        margin-bottom: 0.75rem;
    }
    .table-card-count {
        font-size: 0.85rem;
        font-weight: 500;
        color: #6B7280;
        margin-left: 0.4rem;
    }
    .inv-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 0.88rem;
    }
    .inv-table th {
        text-align: left;
        font-size: 0.7rem;
        font-weight: 700;
        color: #6B7280;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        padding: 0.65rem 0.6rem;
        border-bottom: 1px solid #ECEEF2;
        white-space: nowrap;
    }
    .inv-table td {
        padding: 0.75rem 0.6rem;
        border-bottom: 1px solid #F3F4F6;
        color: #111827;
        vertical-align: middle;
    }
    .inv-table tr:last-child td {
        border-bottom: none;
    }
    .inv-table tr:hover td {
        background: #FAFAFC;
    }
    .num-col {
        text-align: right !important;
        white-space: nowrap;
    }
    .price-cell {
        color: #8B5CF6;
        font-weight: 700;
        text-align: right;
        white-space: nowrap;
    }
    .sku-pill {
        font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
        font-size: 0.78rem;
        color: #374151;
        background: #F3F4F6;
        padding: 0.18rem 0.45rem;
        border-radius: 6px;
        white-space: nowrap;
    }
    .type-pill {
        display: inline-block;
        font-size: 0.73rem;
        font-weight: 600;
        padding: 0.18rem 0.55rem;
        border-radius: 999px;
        background: #F3F4F6;
        color: #374151;
        text-transform: capitalize;
        white-space: nowrap;
    }
    .stock-wrap {
        display: inline-flex;
        align-items: center;
        gap: 0.45rem;
        white-space: nowrap;
    }
    .stock-bar-bg {
        width: 56px;
        height: 6px;
        background: #E5E7EB;
        border-radius: 999px;
        overflow: hidden;
        display: inline-block;
    }
    .stock-bar-fill {
        height: 100%;
        border-radius: 999px;
    }
    .badge {
        display: inline-block;
        font-size: 0.68rem;
        font-weight: 700;
        padding: 0.16rem 0.5rem;
        border-radius: 999px;
        letter-spacing: 0.03em;
        white-space: nowrap;
    }
    .badge-ok {
        background: #DCFCE7;
        color: #166534;
    }
    .badge-low {
        background: #FEF3C7;
        color: #92400E;
    }
    .badge-expired {
        background: #FEE2E2;
        color: #991B1B;
    }
    .empty-state {
        text-align: center;
        padding: 2.25rem 1rem;
        color: #6B7280;
        font-size: 0.92rem;
    }
    div.stButton > button[kind="primary"] {
        background-color: #111827;
        color: #FFFFFF;
        border: 1px solid #111827;
        border-radius: 10px;
        font-weight: 600;
    }
    div.stButton > button[kind="primary"]:hover {
        background-color: #1F2937;
        border-color: #1F2937;
        color: #FFFFFF;
    }
    div[data-testid="stTabs"] button[aria-selected="true"] {
        color: #111827;
        font-weight: 700;
    }
</style>
"""


def _get_service() -> InventoryService:
    """Return the per-session InventoryService instance."""
    if "inventory_service" not in st.session_state:
        st.session_state["inventory_service"] = InventoryService(
            InMemoryProductRepository()
        )
    return st.session_state["inventory_service"]


def _render_kpi_card(value: str, label: str, *, accent: bool = False) -> str:
    value_cls = "kpi-value kpi-value-accent" if accent else "kpi-value"
    return (
        f'<div class="kpi-card">'
        f'<div class="{value_cls}">{html.escape(value)}</div>'
        f'<div class="kpi-label">{html.escape(label)}</div>'
        f"</div>"
    )


def _product_status(product: Product) -> tuple[str, str, str]:
    """Return (label, badge_class, bar_color) for a product."""
    if isinstance(product, PerishableProduct) and product.is_expired():
        return "EXPIRED", "badge-expired", "#EF4444"
    if product.is_low_stock():
        return "LOW", "badge-low", "#F59E0B"
    return "OK", "badge-ok", "#22C55E"


def _render_products_table(title: str, products: list[Product]) -> None:
    """Render a clean rounded card table matching the reference style."""
    if not products:
        st.markdown(
            f'<div class="table-card">'
            f'<div class="table-card-header">{html.escape(title)}'
            f'<span class="table-card-count">0 items</span></div>'
            f'<div class="empty-state">No products to display. Use <b>+ Add Product</b> '
            f"or import a JSON/CSV file from the <b>Data</b> tab.</div>"
            f"</div>",
            unsafe_allow_html=True,
        )
        return

    rows_html: list[str] = []
    for product in products:
        label, badge_cls, bar_color = _product_status(product)
        denom = max(product.reorder_level * 2, product.quantity, 1)
        pct = min(100, round((product.quantity / denom) * 100))
        value = product.calculate_inventory_value()
        extra = ""
        if isinstance(product, PerishableProduct):
            extra = f' <span style="color:#6B7280;font-size:0.75rem;">(exp {product.expiry_date.isoformat()})</span>'

        rows_html.append(
            "<tr>"
            f'<td><span class="sku-pill">{html.escape(product.sku)}</span></td>'
            f"<td><b>{html.escape(product.name)}</b>{extra}</td>"
            f"<td>{html.escape(product.category)}</td>"
            f'<td><span class="type-pill">{html.escape(product.product_type)}</span></td>'
            f'<td><span class="stock-wrap">'
            f'<span style="min-width:22px;font-weight:600;">{product.quantity}</span>'
            f'<span class="stock-bar-bg">'
            f'<span class="stock-bar-fill" style="width:{pct}%;background:{bar_color};"></span>'
            f"</span>"
            f'<span class="badge {badge_cls}">{label}</span>'
            f"</span></td>"
            f'<td class="num-col">{product.reorder_level}</td>'
            f'<td class="price-cell">{html.escape(format_currency(product.unit_price))}</td>'
            f'<td class="num-col">{html.escape(format_currency(value))}</td>'
            "</tr>"
        )

    st.markdown(
        f'<div class="table-card">'
        f'<div class="table-card-header">{html.escape(title)}'
        f'<span class="table-card-count">{len(products)} item(s)</span></div>'
        f'<table class="inv-table">'
        f"<thead><tr>"
        f"<th>SKU</th>"
        f"<th>Product</th>"
        f"<th>Category</th>"
        f"<th>Type</th>"
        f"<th>Stock</th>"
        f'<th class="num-col">Reorder</th>'
        f'<th class="num-col">Unit Price</th>'
        f'<th class="num-col">Value</th>'
        f"</tr></thead>"
        f"<tbody>{''.join(rows_html)}</tbody>"
        f"</table></div>",
        unsafe_allow_html=True,
    )


@st.dialog("Add Product")
def _add_product_dialog(service: InventoryService) -> None:
    """Modal dialog to create a Physical, Perishable, or Digital product."""
    product_type = st.selectbox(
        "Product Type",
        options=("physical", "perishable", "digital"),
        format_func=str.capitalize,
    )

    with st.form("add_product_form", clear_on_submit=False):
        col1, col2 = st.columns(2)
        with col1:
            sku = st.text_input("SKU", placeholder="e.g. PHY-001")
            name = st.text_input("Name", placeholder="e.g. Mechanical Keyboard")
            unit_price = st.text_input("Unit Price", placeholder="e.g. 49.99")
            reorder_level = st.number_input(
                "Reorder Level", min_value=0, value=5, step=1
            )
        with col2:
            category = st.text_input("Category", placeholder="e.g. Electronics")
            quantity = st.number_input("Initial Quantity", min_value=0, value=0, step=1)
            weight_kg = ""
            expiry_val = date.today()
            download_url = ""
            file_size_mb = ""
            if product_type in {"physical", "perishable"}:
                weight_kg = st.text_input("Weight (kg)", placeholder="e.g. 1.25")
            if product_type == "perishable":
                expiry_val = st.date_input("Expiry Date", value=date.today())
            if product_type == "digital":
                download_url = st.text_input(
                    "Download URL", placeholder="https://example.com/file"
                )
                file_size_mb = st.text_input("File Size (MB)", placeholder="e.g. 15.50")

        submitted = st.form_submit_button(
            "Add Product", type="primary", use_container_width=True
        )
        if submitted:
            try:
                if product_type == "physical":
                    product: Product = PhysicalProduct(
                        sku=sku,
                        name=name,
                        category=category,
                        unit_price=unit_price,
                        weight_kg=weight_kg,
                        quantity=int(quantity),
                        reorder_level=int(reorder_level),
                    )
                elif product_type == "perishable":
                    product = PerishableProduct(
                        sku=sku,
                        name=name,
                        category=category,
                        unit_price=unit_price,
                        weight_kg=weight_kg,
                        expiry_date=expiry_val,
                        quantity=int(quantity),
                        reorder_level=int(reorder_level),
                    )
                else:
                    product = DigitalProduct(
                        sku=sku,
                        name=name,
                        category=category,
                        unit_price=unit_price,
                        download_url=download_url,
                        file_size_mb=file_size_mb,
                        quantity=int(quantity),
                        reorder_level=int(reorder_level),
                    )
                saved = service.add_product(product)
                st.session_state["flash_message"] = (
                    f"Added product '{saved.sku}' ({saved.name})."
                )
                st.rerun()
            except InventoryError as exc:
                st.error(exc.message)


def _render_products_tab(
    service: InventoryService, all_products: list[Product]
) -> None:
    categories = sorted({p.category for p in all_products})

    f1, f2, f3 = st.columns([2.2, 2.0, 1.3])
    with f1:
        query = st.text_input(
            "Search",
            placeholder="Search by name or SKU...",
            label_visibility="collapsed",
        )
    with f2:
        selected_type = st.segmented_control(
            "Type",
            options=("All", "Physical", "Perishable", "Digital"),
            default="All",
            label_visibility="collapsed",
        )
    with f3:
        selected_category = st.selectbox(
            "Category",
            options=("All Categories", *categories),
            label_visibility="collapsed",
        )

    t1, t2, _ = st.columns([1.2, 1.2, 4.0])
    with t1:
        low_only = st.toggle("Low Stock Only", value=False)
    with t2:
        expired_only = st.toggle("Expired Only", value=False)

    filtered = service.list_products(
        category=None if selected_category == "All Categories" else selected_category,
        product_type=(
            None
            if not selected_type or selected_type == "All"
            else selected_type.lower()
        ),
        search_query=query or None,
    )
    if low_only:
        filtered = [p for p in filtered if p.is_low_stock()]
    if expired_only:
        filtered = [
            p for p in filtered if isinstance(p, PerishableProduct) and p.is_expired()
        ]

    _render_products_table("Products", filtered)

    if not all_products:
        return

    with st.expander("Inspect, Update, or Delete Product", expanded=False):
        sku_options = [p.sku for p in all_products]
        selected_sku = st.selectbox("Select SKU", options=sku_options, key="manage_sku")
        current = service.get_product(selected_sku)

        d1, d2, d3, d4 = st.columns(4)
        d1.metric("Type", current.product_type.capitalize())
        d2.metric("Handling Cost", format_currency(current.calculate_handling_cost()))
        d3.metric("Created (UTC)", current.created_at.strftime("%Y-%m-%d %H:%M"))
        d4.metric("Updated (UTC)", current.updated_at.strftime("%Y-%m-%d %H:%M"))

        if isinstance(current, DigitalProduct):
            st.caption(
                f"Download URL: {current.download_url}  •  File Size: {current.file_size_mb} MB"
            )
        elif isinstance(current, PerishableProduct):
            st.caption(
                f"Weight: {current.weight_kg} kg  •  Expiry: {current.expiry_date.isoformat()}"
            )
        elif isinstance(current, PhysicalProduct):
            st.caption(f"Weight: {current.weight_kg} kg")

        with st.form(f"update_form_{current.sku}"):
            u1, u2 = st.columns(2)
            with u1:
                new_name = st.text_input("Name", value=current.name)
                new_price = st.text_input("Unit Price", value=str(current.unit_price))
                new_reorder = st.number_input(
                    "Reorder Level",
                    min_value=0,
                    value=current.reorder_level,
                    step=1,
                )
            with u2:
                new_category = st.text_input("Category", value=current.category)
                new_weight = ""
                new_expiry = date.today()
                new_url = ""
                new_size = ""
                if isinstance(current, PhysicalProduct):
                    new_weight = st.text_input(
                        "Weight (kg)", value=str(current.weight_kg)
                    )
                if isinstance(current, PerishableProduct):
                    new_expiry = st.date_input("Expiry Date", value=current.expiry_date)
                if isinstance(current, DigitalProduct):
                    new_url = st.text_input("Download URL", value=current.download_url)
                    new_size = st.text_input(
                        "File Size (MB)", value=str(current.file_size_mb)
                    )

            save_changes = st.form_submit_button("Save Changes", type="primary")
            if save_changes:
                updates: dict[str, Any] = {
                    "name": new_name,
                    "category": new_category,
                    "unit_price": new_price,
                    "reorder_level": int(new_reorder),
                }
                if isinstance(current, PhysicalProduct):
                    updates["weight_kg"] = new_weight
                if isinstance(current, PerishableProduct):
                    updates["expiry_date"] = new_expiry
                if isinstance(current, DigitalProduct):
                    updates["download_url"] = new_url
                    updates["file_size_mb"] = new_size
                try:
                    service.update_product(current.sku, **updates)
                    st.session_state["flash_message"] = (
                        f"Updated product '{current.sku}'."
                    )
                    st.rerun()
                except InventoryError as exc:
                    st.error(exc.message)

        confirm_delete = st.checkbox(
            f"Confirm permanent deletion of '{current.sku}'",
            key=f"confirm_del_{current.sku}",
        )
        if st.button(
            "Delete Product", disabled=not confirm_delete, key=f"del_btn_{current.sku}"
        ):
            try:
                service.delete_product(current.sku)
                st.session_state["flash_message"] = f"Deleted product '{current.sku}'."
                st.rerun()
            except InventoryError as exc:
                st.error(exc.message)


def _render_stock_tab(service: InventoryService, all_products: list[Product]) -> None:
    if not all_products:
        st.info("Add a product first to manage stock levels.")
        return

    labels = {p.sku: f"{p.sku} — {p.name} (qty: {p.quantity})" for p in all_products}
    sku = st.selectbox(
        "Select Product", options=list(labels.keys()), format_func=labels.get
    )
    product = service.get_product(sku)
    status_label, _, _ = _product_status(product)

    s1, s2, s3, s4 = st.columns(4)
    s1.metric("Current Quantity", product.quantity)
    s2.metric("Reorder Level", product.reorder_level)
    s3.metric("Status", status_label)
    s4.metric("Inventory Value", format_currency(product.calculate_inventory_value()))

    c_add, c_rem = st.columns(2)
    with c_add, st.form("add_stock_form"):
        st.subheader("Add Stock")
        add_amount = st.number_input("Quantity to Add", min_value=1, value=1, step=1)
        if st.form_submit_button("Add Stock", type="primary", use_container_width=True):
            try:
                updated = service.add_stock(product.sku, int(add_amount))
                st.session_state["flash_message"] = (
                    f"Added {int(add_amount)} unit(s) to '{updated.sku}'. "
                    f"New quantity: {updated.quantity}."
                )
                st.rerun()
            except InventoryError as exc:
                st.error(exc.message)

    with c_rem, st.form("remove_stock_form"):
        st.subheader("Remove Stock")
        rem_amount = st.number_input("Quantity to Remove", min_value=1, value=1, step=1)
        if st.form_submit_button("Remove Stock", use_container_width=True):
            try:
                updated = service.remove_stock(product.sku, int(rem_amount))
                msg = (
                    f"Removed {int(rem_amount)} unit(s) from '{updated.sku}'. "
                    f"New quantity: {updated.quantity}."
                )
                if updated.is_low_stock():
                    msg += " (Low stock warning)"
                st.session_state["flash_message"] = msg
                st.rerun()
            except InventoryError as exc:
                st.error(exc.message)


def _render_alerts_tab(service: InventoryService) -> None:
    low_stock = service.get_low_stock_products()
    expired = service.get_expired_products()

    a1, a2, a3 = st.columns(3)
    a1.metric("Low-Stock Products", len(low_stock))
    a2.metric("Expired Perishables", len(expired))
    a3.metric(
        "Total Handling Cost", format_currency(service.calculate_total_handling_cost())
    )

    _render_products_table("Low-Stock Products", low_stock)
    _render_products_table("Expired Perishable Products", list(expired))


def _serialize_via_repo(products: list[Product], fmt: str) -> bytes:
    suffix = f".{fmt}"
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir) / f"inventory{suffix}"
        repo = JSONRepository(tmp_path) if fmt == "json" else CSVRepository(tmp_path)
        repo.save(products)
        return tmp_path.read_bytes()


def _render_data_tab(service: InventoryService, all_products: list[Product]) -> None:
    st.caption(
        "Export and import your inventory using JSON or CSV while preserving concrete product types. "
        "On Streamlit Community Cloud, local disk storage is ephemeral — download backups to keep data."
    )

    col_exp, col_imp = st.columns(2)
    with col_exp:
        st.subheader("Export / Download")
        json_bytes = _serialize_via_repo(all_products, "json")
        csv_bytes = _serialize_via_repo(all_products, "csv")
        st.download_button(
            "Download JSON",
            data=json_bytes,
            file_name="inventory.json",
            mime="application/json",
            use_container_width=True,
        )
        st.download_button(
            "Download CSV",
            data=csv_bytes,
            file_name="inventory.csv",
            mime="text/csv",
            use_container_width=True,
        )

        st.divider()
        st.subheader("Save to Local File")
        save_fmt = st.selectbox("Format", options=("json", "csv"), key="local_save_fmt")
        default_file = str(Path("data") / f"inventory.{save_fmt}")
        target_str = st.text_input(
            "File Path", value=default_file, key="local_save_path"
        )
        if st.button("Save Data", use_container_width=True):
            try:
                target_path = Path(target_str)
                repo = (
                    JSONRepository(target_path)
                    if save_fmt == "json"
                    else CSVRepository(target_path)
                )
                repo.save(all_products)
                st.success(f"Saved {len(all_products)} product(s) to '{target_path}'.")
            except InventoryError as exc:
                st.error(exc.message)

    with col_imp:
        st.subheader("Import / Upload")
        uploaded = st.file_uploader(
            "Upload JSON or CSV inventory file",
            type=["json", "csv"],
        )
        overwrite = st.checkbox("Overwrite existing SKUs", value=False)
        if uploaded is not None and st.button(
            "Import Products",
            type="primary",
            use_container_width=True,
        ):
            ext = Path(uploaded.name).suffix.lower()
            try:
                with tempfile.TemporaryDirectory() as tmp_dir:
                    tmp_path = Path(tmp_dir) / f"upload{ext}"
                    tmp_path.write_bytes(uploaded.getvalue())
                    repo = (
                        JSONRepository(tmp_path)
                        if ext == ".json"
                        else CSVRepository(tmp_path)
                    )
                    imported_products = repo.load()
                temp_repo = InMemoryProductRepository(imported_products)
                count = service.import_from(temp_repo, overwrite=overwrite)
                st.session_state["flash_message"] = (
                    f"Imported {count} product(s) from '{uploaded.name}'."
                )
                st.rerun()
            except InventoryError as exc:
                st.error(exc.message)


def main() -> None:
    """Configure page layout and render the Streamlit inventory app."""
    st.set_page_config(
        page_title="Product Inventory",
        page_icon="📦",
        layout="wide",
    )
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

    service = _get_service()
    all_products = service.get_all_products()
    low_count = len(service.get_low_stock_products())
    expired_count = len(service.get_expired_products())
    total_qty = sum(p.quantity for p in all_products)
    in_stock_count = sum(1 for p in all_products if p.quantity > 0)
    total_value: Decimal = service.get_total_inventory_value()

    h_left, h_right = st.columns([4, 1])
    with h_left:
        st.markdown(
            f'<div class="inv-header">'
            f'<span class="inv-icon">📦</span>'
            f'<span class="inv-title">Product Inventory</span>'
            f'<span class="inv-subtitle">{len(all_products)} product(s)</span>'
            f"</div>",
            unsafe_allow_html=True,
        )
    with h_right:
        if st.button("+ Add Product", type="primary", use_container_width=True):
            _add_product_dialog(service)

    flash = st.session_state.pop("flash_message", None)
    if flash:
        st.success(flash)

    k1, k2, k3, k4 = st.columns(4)
    k1.markdown(
        _render_kpi_card(str(len(all_products)), "Total Products"),
        unsafe_allow_html=True,
    )
    k2.markdown(
        _render_kpi_card(str(in_stock_count), "In Stock"), unsafe_allow_html=True
    )
    k3.markdown(
        _render_kpi_card(str(total_qty), "Total Quantity"), unsafe_allow_html=True
    )
    k4.markdown(
        _render_kpi_card(format_currency(total_value), "Total Value", accent=True),
        unsafe_allow_html=True,
    )

    tab_products, tab_stock, tab_alerts, tab_data = st.tabs(
        [
            f"Products ({len(all_products)})",
            "Stock",
            f"Alerts ({low_count + expired_count})",
            "Data",
        ]
    )

    with tab_products:
        _render_products_tab(service, all_products)
    with tab_stock:
        _render_stock_tab(service, all_products)
    with tab_alerts:
        _render_alerts_tab(service)
    with tab_data:
        _render_data_tab(service, all_products)


if __name__ == "__main__":
    main()
