"""Integration tests for InventoryCLI and __main__ entrypoint."""

from pathlib import Path

import pytest

from inventory_engine.__main__ import main
from inventory_engine.cli import (
    InventoryCLI,
    format_product_detail,
    format_product_table,
)
from inventory_engine.models import DigitalProduct, PerishableProduct, PhysicalProduct
from inventory_engine.repositories import (
    CSVRepository,
    InMemoryProductRepository,
    JSONRepository,
)
from inventory_engine.services import InventoryService


def _run_cli_with_inputs(
    service: InventoryService,
    inputs: list[str],
) -> list[str]:
    iterator = iter(inputs)
    outputs: list[str] = []
    cli = InventoryCLI(
        service,
        input_fn=lambda _prompt: next(iterator),
        output_fn=outputs.append,
    )
    cli.run()
    return outputs


def test_cli_full_menu_workflow_and_save_json_csv(tmp_path: Path) -> None:
    service = InventoryService(InMemoryProductRepository())
    json_out = tmp_path / "out.json"
    csv_out = tmp_path / "out.csv"
    inputs = [
        # Empty inventory check
        "2",
        "8",
        # Add physical, perishable, digital
        "1",
        "physical",
        "PHY-1",
        "Desk",
        "Furniture",
        "150.00",
        "4",
        "",
        "10.00",
        "1",
        "perishable",
        "PER-1",
        "Milk",
        "Dairy",
        "3.50",
        "2",
        "5",
        "1.00",
        "2027-06-01",
        "1",
        "digital",
        "DIG-1",
        "Ebook",
        "Books",
        "20.00",
        "10",
        "3",
        "https://example.com/e.pdf",
        "12.00",
        # View all
        "2",
        # Search matching and non-matching
        "3",
        "desk",
        "3",
        "does-not-exist",
        # Update physical
        "4",
        "PHY-1",
        "Oak Desk",
        "Furniture",
        "175.00",
        "5",
        "12.00",
        # Update perishable (no changes, then change expiry)
        "4",
        "PER-1",
        "",
        "",
        "",
        "",
        "",
        "",
        "4",
        "PER-1",
        "",
        "",
        "",
        "",
        "",
        "2027-07-01",
        # Update digital
        "4",
        "DIG-1",
        "",
        "",
        "",
        "",
        "https://example.com/e2.pdf",
        "15.00",
        # Add & remove stock (triggers low-stock warning)
        "6",
        "PHY-1",
        "2",
        "7",
        "PHY-1",
        "3",
        # Calculate inventory value
        "8",
        # Save data to JSON and CSV
        "9",
        "json",
        str(json_out),
        "9",
        "csv",
        str(csv_out),
        # Delete cancelled then confirmed
        "5",
        "DIG-1",
        "n",
        "5",
        "DIG-1",
        "y",
        # Exit
        "10",
    ]

    outputs = _run_cli_with_inputs(service, inputs)
    joined = "\n".join(outputs)

    assert "PYTHON INVENTORY ENGINE" in joined
    assert "No products found." in joined
    assert "[Success] Added product 'PHY-1'" in joined
    assert "[Success] Added product 'PER-1'" in joined
    assert "[Success] Added product 'DIG-1'" in joined
    assert service.get_product("PHY-1").name == "Oak Desk"
    assert "No products matched 'does-not-exist'." in joined
    assert "No changes provided." in joined
    assert "[Success] Updated product 'PHY-1'." in joined
    assert "[Success] Added 2 unit(s)" in joined
    assert "[WARNING: Low stock]" in joined
    assert "=== Inventory Summary ===" in joined
    assert "Total Inventory Value:" in joined
    assert "[Success] Saved 3 product(s)" in joined
    assert "Deletion cancelled." in joined
    assert "[Success] Deleted product 'DIG-1'." in joined
    assert "Goodbye!" in joined

    assert len(JSONRepository(json_out).load()) == 3
    assert len(CSVRepository(csv_out).load()) == 3


def test_cli_recovers_gracefully_from_errors_and_invalid_inputs() -> None:
    service = InventoryService(InMemoryProductRepository())
    inputs = [
        "99",  # invalid menu choice
        "1",
        "invalid_type",  # unknown product type
        "1",
        "perishable",
        "P-1",
        "Juice",
        "Drinks",
        "2.00",
        "5",
        "2",
        "1.00",
        "not-a-date",
        "3",
        "   ",  # empty search query
        "6",
        "P-1",
        "abc",  # non-integer stock
        "4",
        "MISSING",  # ProductNotFoundError
        "9",
        "xml",  # invalid storage format
        "q",
    ]
    outputs = _run_cli_with_inputs(service, inputs)
    joined = "\n".join(outputs)

    assert "Invalid choice '99'" in joined
    assert "Unknown product type" in joined
    assert "YYYY-MM-DD" in joined
    assert "Search query cannot be empty." in joined
    assert "whole integer" in joined
    assert "not found" in joined
    assert "'json' or 'csv'" in joined


def test_cli_handles_eof_and_keyboard_interrupt() -> None:
    service = InventoryService(InMemoryProductRepository())
    outputs: list[str] = []

    def raise_eof(_prompt: str) -> str:
        raise EOFError()

    cli = InventoryCLI(service, input_fn=raise_eof, output_fn=outputs.append)
    cli.run()
    assert any("Goodbye!" in line for line in outputs)

    outputs2: list[str] = []
    prompts = iter(["3"])

    def interrupt_on_second(_prompt: str) -> str:
        try:
            return next(prompts)
        except StopIteration as exc:
            raise KeyboardInterrupt() from exc

    cli2 = InventoryCLI(
        service, input_fn=interrupt_on_second, output_fn=outputs2.append
    )
    cli2.run()
    assert any("cancelled" in line.lower() for line in outputs2)


def test_formatter_truncation_and_details(
    sample_physical: PhysicalProduct,
    sample_perishable: PerishableProduct,
    sample_digital: DigitalProduct,
) -> None:
    assert format_product_table([]) == "No products found."

    long_item = PhysicalProduct(
        "LONG-1",
        "A Very Long Product Name Exceeding Width",
        "LongCategoryNameHere",
        "9.99",
        "1.00",
        quantity=1,
    )
    table = format_product_table([long_item, sample_perishable, sample_digital])
    assert "..." in table
    assert "Download URL" in format_product_detail(sample_digital)
    assert "Weight (kg)" in format_product_detail(sample_physical)
    assert "Expiry Date" in format_product_detail(sample_perishable)


def test_main_entrypoint_startup_and_corrupt_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    json_path = tmp_path / "app.json"
    monkeypatch.setattr("builtins.input", lambda _prompt: "10")
    assert main(["--format", "json", "--file", str(json_path)]) == 0

    csv_path = tmp_path / "app.csv"
    assert main(["--format", "csv", "--file", str(csv_path)]) == 0

    bad_file = tmp_path / "corrupt.json"
    bad_file.write_text("{broken", encoding="utf-8")
    assert main(["--format", "json", "--file", str(bad_file)]) == 1
