"""Integration tests for CsvProductRepository."""

import csv
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from inventory_engine.exceptions import CSVStorageError
from inventory_engine.models import DigitalProduct, PerishableProduct, PhysicalProduct
from inventory_engine.repositories import CSV_COLUMNS, CsvProductRepository


def test_csv_repo_polymorphic_round_trip_with_special_chars(tmp_path: Path) -> None:
    target = tmp_path / "nested" / "inventory.csv"
    ts = datetime(2026, 12, 31, 9, 15, tzinfo=UTC)
    items = [
        PhysicalProduct(
            "PHY-1",
            'Chair, "Deluxe"\nOak',
            "Furniture",
            "149.95",
            "7.25",
            quantity=5,
            created_at=ts,
        ),
        PerishableProduct(
            "PER-1",
            "Café Latte",
            "Beverages",
            "4.75",
            "0.30",
            expiry_date=date(2027, 3, 15),
            quantity=12,
            created_at=ts,
        ),
        DigitalProduct(
            "DIG-1",
            "Pro Plugin",
            "Software",
            "39.00",
            "https://example.com/plugin.whl",
            "4.50",
            quantity=25,
            created_at=ts,
        ),
    ]

    repo = CsvProductRepository(target)
    assert repo.list_all() == []
    for item in items:
        repo.add(item)

    reloaded = CsvProductRepository(target)
    assert len(reloaded.list_all()) == 3
    for original in items:
        assert reloaded.get(original.sku) == original


def test_csv_repo_missing_header_and_columns(tmp_path: Path) -> None:
    empty_file = tmp_path / "empty.csv"
    empty_file.write_text("", encoding="utf-8")
    with pytest.raises(CSVStorageError):
        CsvProductRepository(empty_file)

    bad_header = tmp_path / "bad_header.csv"
    bad_header.write_text("sku,name\nP-1,Item\n", encoding="utf-8")
    with pytest.raises(CSVStorageError) as exc_info:
        CsvProductRepository(bad_header)
    assert "missing column" in str(exc_info.value)


def test_csv_repo_rejects_duplicate_skus_and_write_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "inventory.csv"
    repo = CsvProductRepository(target)
    item = PhysicalProduct("PHY-1", "Bolt", "Hardware", "0.50", "0.05", quantity=100)
    repo.add(item)

    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == ",".join(CSV_COLUMNS)
    target.write_text(
        "\n".join([lines[0], lines[1], lines[1]]) + "\n", encoding="utf-8"
    )

    with pytest.raises(CSVStorageError):
        CsvProductRepository(target)

    # Restore valid file, then simulate write failure
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    clean_repo = CsvProductRepository(target)

    def fail_replace(self: Path, dst: Path) -> Path:
        raise OSError("permission denied")

    monkeypatch.setattr(Path, "replace", fail_replace)
    with pytest.raises(CSVStorageError) as exc_info:
        clean_repo.delete("PHY-1")
    assert isinstance(exc_info.value.__cause__, OSError)
    assert clean_repo.exists("PHY-1")


def test_csv_repo_wraps_csv_error_on_save(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "inventory.csv"
    repo = CsvProductRepository(target)

    def fail_writer(*args: object, **kwargs: object) -> object:
        raise csv.Error("bad delimiter")

    monkeypatch.setattr(csv, "DictWriter", fail_writer)
    with pytest.raises(CSVStorageError) as exc_info:
        repo.add(PhysicalProduct("PHY-2", "Nut", "Hardware", "0.25", "0.02"))
    assert isinstance(exc_info.value.__cause__, csv.Error)


def test_csv_repo_wraps_os_error_on_read(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "locked.csv"
    target.write_text(",".join(CSV_COLUMNS) + "\n", encoding="utf-8")

    def fail_open(self: Path, *args: object, **kwargs: object) -> object:
        raise PermissionError("locked")

    monkeypatch.setattr(Path, "open", fail_open)
    with pytest.raises(CSVStorageError) as exc_info:
        CsvProductRepository(target)
    assert isinstance(exc_info.value.__cause__, PermissionError)
