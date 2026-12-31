"""Integration tests for BaseRepository, JSONRepository, and CSVRepository."""

import csv
import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from inventory_engine.exceptions import (
    CSVStorageError,
    DuplicateProductError,
    JSONStorageError,
    PersistenceError,
)
from inventory_engine.models import (
    DigitalProduct,
    PerishableProduct,
    PhysicalProduct,
    Product,
)
from inventory_engine.repositories import (
    CSV_COLUMNS,
    BaseRepository,
    CSVRepository,
    JSONRepository,
)


def _sample_catalog() -> list[Product]:
    ts = datetime(2026, 12, 31, 14, 0, tzinfo=UTC)
    return [
        PhysicalProduct(
            "PHY-1",
            'Chair, "Ergonomic"\nOak',
            "Furniture",
            "249.95",
            "8.50",
            quantity=4,
            created_at=ts,
        ),
        PerishableProduct(
            "PER-1",
            "抹茶 Yogurt",
            "Dairy",
            "5.25",
            "0.40",
            expiry_date=date(2027, 4, 15),
            quantity=12,
            created_at=ts,
        ),
        DigitalProduct(
            "DIG-1",
            "Design Kit",
            "Assets",
            "49.00",
            "https://example.com/kit.zip",
            "320.75",
            quantity=100,
            created_at=ts,
        ),
    ]


def test_base_repository_is_abstract(tmp_path: Path) -> None:
    with pytest.raises(TypeError):
        BaseRepository(tmp_path / "data.json")  # type: ignore[abstract]


@pytest.mark.parametrize(
    ("repo_cls", "filename"),
    [
        (JSONRepository, "inventory.json"),
        (CSVRepository, "inventory.csv"),
    ],
)
def test_polymorphic_save_load_preserves_product_types(
    tmp_path: Path,
    repo_cls: type[BaseRepository],
    filename: str,
) -> None:
    target = tmp_path / "nested" / filename
    repo: BaseRepository = repo_cls(target)
    assert isinstance(repo, BaseRepository)
    assert repo.file_path == target
    assert repo.load() == []  # missing file handled gracefully

    catalog = _sample_catalog()
    repo.save(catalog)
    assert target.exists()

    # Load from a brand-new repository instance to verify true disk persistence
    reloaded = repo_cls(target).load()
    assert len(reloaded) == 3
    for original, restored in zip(catalog, reloaded, strict=True):
        assert type(restored) is type(original)
        assert restored == original

    # Empty collection round-trip
    repo.save([])
    assert repo_cls(target).load() == []


@pytest.mark.parametrize(
    ("repo_cls", "filename", "error_cls"),
    [
        (JSONRepository, "inv.json", JSONStorageError),
        (CSVRepository, "inv.csv", CSVStorageError),
    ],
)
def test_save_rejects_duplicate_skus_and_non_products(
    tmp_path: Path,
    repo_cls: type[BaseRepository],
    filename: str,
    error_cls: type[PersistenceError],
) -> None:
    repo: BaseRepository = repo_cls(tmp_path / filename)
    item = _sample_catalog()[0]

    with pytest.raises(DuplicateProductError):
        repo.save([item, item.clone()])

    with pytest.raises(error_cls) as exc_info:
        repo.save(["not-a-product"])  # type: ignore[list-item]
    assert isinstance(exc_info.value.__cause__, PersistenceError)
    assert not (tmp_path / filename).exists()


def test_json_repository_handles_malformed_data_and_io_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{corrupt", encoding="utf-8")
    with pytest.raises(JSONStorageError) as exc_decode:
        JSONRepository(bad_json).load()
    assert isinstance(exc_decode.value.__cause__, json.JSONDecodeError)

    wrong_root = tmp_path / "list.json"
    wrong_root.write_text("[]", encoding="utf-8")
    with pytest.raises(JSONStorageError):
        JSONRepository(wrong_root).load()

    wrong_products = tmp_path / "wrong.json"
    wrong_products.write_text(json.dumps({"products": "nope"}), encoding="utf-8")
    with pytest.raises(JSONStorageError):
        JSONRepository(wrong_products).load()

    bad_record = tmp_path / "bad_record.json"
    bad_record.write_text(
        json.dumps({"schema_version": "1.0", "products": [{"sku": "X"}]}),
        encoding="utf-8",
    )
    with pytest.raises(JSONStorageError) as exc_rec:
        JSONRepository(bad_record).load()
    assert isinstance(exc_rec.value.__cause__, PersistenceError)
    assert exc_rec.value.record_index == 0

    dup_file = tmp_path / "dup.json"
    repo = JSONRepository(dup_file)
    item = _sample_catalog()[0]
    repo.save([item])
    payload = json.loads(dup_file.read_text(encoding="utf-8"))
    payload["products"].append(dict(payload["products"][0]))
    dup_file.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(JSONStorageError) as exc_dup:
        repo.load()
    assert "Duplicate SKU" in str(exc_dup.value)

    # Atomic write failure keeps original file intact and cleans up temp file
    original_text = dup_file.read_text(encoding="utf-8")
    monkeypatch.setattr(
        Path,
        "replace",
        lambda self, dst: (_ for _ in ()).throw(OSError("disk full")),
    )
    with pytest.raises(JSONStorageError) as exc_write:
        repo.save([item])
    assert isinstance(exc_write.value.__cause__, OSError)
    assert dup_file.read_text(encoding="utf-8") == original_text
    assert not dup_file.with_suffix(".json.tmp").exists()

    # Permission error on read is chained
    monkeypatch.setattr(
        Path,
        "read_text",
        lambda self, encoding="utf-8": (_ for _ in ()).throw(PermissionError("denied")),
    )
    with pytest.raises(JSONStorageError) as exc_read:
        repo.load()
    assert isinstance(exc_read.value.__cause__, PermissionError)


def test_csv_repository_handles_malformed_data_and_io_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    empty_csv = tmp_path / "empty.csv"
    empty_csv.write_text("", encoding="utf-8")
    with pytest.raises(CSVStorageError):
        CSVRepository(empty_csv).load()

    missing_cols = tmp_path / "missing.csv"
    missing_cols.write_text("sku,name\nPHY-1,Item\n", encoding="utf-8")
    with pytest.raises(CSVStorageError) as exc_cols:
        CSVRepository(missing_cols).load()
    assert "missing column" in str(exc_cols.value)

    target = tmp_path / "inv.csv"
    repo = CSVRepository(target)
    item = _sample_catalog()[1]
    repo.save([item])
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == ",".join(CSV_COLUMNS)

    # Corrupt row triggers chained CSVStorageError
    bad_row = target.with_name("bad_row.csv")
    bad_row.write_text(f"{lines[0]}\nphysical,PHY-1,OnlyName\n", encoding="utf-8")
    with pytest.raises(CSVStorageError) as exc_row:
        CSVRepository(bad_row).load()
    assert isinstance(exc_row.value.__cause__, PersistenceError)

    # Duplicate SKU row in file
    dup_csv = target.with_name("dup.csv")
    dup_csv.write_text(
        "\n".join([lines[0], lines[1], lines[1]]) + "\n", encoding="utf-8"
    )
    with pytest.raises(CSVStorageError) as exc_dup:
        CSVRepository(dup_csv).load()
    assert "Duplicate SKU" in str(exc_dup.value)

    # csv.Error on save is chained
    monkeypatch.setattr(
        csv,
        "DictWriter",
        lambda *args, **kwargs: (_ for _ in ()).throw(csv.Error("bad dialect")),
    )
    with pytest.raises(CSVStorageError) as exc_csv_save:
        repo.save([item])
    assert isinstance(exc_csv_save.value.__cause__, csv.Error)

    # Permission error on read is chained
    monkeypatch.setattr(
        Path,
        "open",
        lambda self, *args, **kwargs: (_ for _ in ()).throw(PermissionError("locked")),
    )
    with pytest.raises(CSVStorageError) as exc_read:
        repo.load()
    assert isinstance(exc_read.value.__cause__, PermissionError)
