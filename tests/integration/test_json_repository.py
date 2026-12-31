"""Integration tests for JsonProductRepository."""

import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from inventory_engine.exceptions import (
    DuplicateProductError,
    JSONStorageError,
    PersistenceError,
    ProductNotFoundError,
)
from inventory_engine.models import DigitalProduct, PerishableProduct, PhysicalProduct
from inventory_engine.repositories import JSON_SCHEMA_VERSION, JsonProductRepository


def _sample_products() -> list[PhysicalProduct | PerishableProduct | DigitalProduct]:
    ts = datetime(2026, 12, 31, 8, 0, tzinfo=UTC)
    return [
        PhysicalProduct(
            "PHY-1", "Café Mug", "Kitchen", "12.50", "0.35", quantity=10, created_at=ts
        ),
        PerishableProduct(
            "PER-1",
            "抹茶 Cake",
            "Bakery",
            "18.00",
            "0.80",
            expiry_date=date(2027, 1, 20),
            quantity=4,
            created_at=ts,
        ),
        DigitalProduct(
            "DIG-1",
            "Audio Pack",
            "Media",
            "24.99",
            "https://example.com/audio.zip",
            "120.50",
            quantity=50,
            created_at=ts,
        ),
    ]


def test_json_repo_missing_file_starts_empty_and_creates_parent_dirs(
    tmp_path: Path,
) -> None:
    target = tmp_path / "nested" / "inventory.json"
    repo = JsonProductRepository(target)
    assert repo.file_path == target
    assert repo.list_all() == []
    assert not repo.exists("PHY-1")

    item = _sample_products()[0]
    repo.add(item)
    assert target.exists()

    raw = json.loads(target.read_text(encoding="utf-8"))
    assert raw["schema_version"] == JSON_SCHEMA_VERSION
    assert len(raw["products"]) == 1


def test_json_repo_full_crud_and_reload_durability(tmp_path: Path) -> None:
    target = tmp_path / "inventory.json"
    repo = JsonProductRepository(target)
    samples = _sample_products()
    for item in samples:
        repo.add(item)

    # Defensive copy check: mutating returned object does not alter stored cache
    fetched = repo.get("phy-1")
    fetched.add_stock(99)
    assert repo.get("PHY-1").quantity == 10

    # Update & persist
    fetched_for_update = repo.get("PHY-1")
    fetched_for_update.update_details(name="Espresso Mug", unit_price="14.00")
    repo.update(fetched_for_update)

    # Reload via fresh repository instance
    reloaded = JsonProductRepository(target)
    assert len(reloaded.list_all()) == 3
    assert reloaded.exists("per-1")
    assert reloaded.get("PHY-1").name == "Espresso Mug"
    assert isinstance(reloaded.get("PER-1"), PerishableProduct)
    assert isinstance(reloaded.get("DIG-1"), DigitalProduct)
    assert reloaded.get("PER-1").name == "抹茶 Cake"

    reloaded.delete("dig-1")
    final_repo = JsonProductRepository(target)
    assert not final_repo.exists("DIG-1")
    assert len(final_repo.list_all()) == 2


def test_json_repo_error_conditions(tmp_path: Path) -> None:
    target = tmp_path / "inventory.json"
    repo = JsonProductRepository(target)
    item = _sample_products()[0]
    repo.add(item)

    with pytest.raises(DuplicateProductError):
        repo.add(item)
    with pytest.raises(ProductNotFoundError):
        repo.get("MISSING")
    with pytest.raises(ProductNotFoundError):
        repo.delete("MISSING")
    with pytest.raises(ProductNotFoundError):
        repo.update(_sample_products()[1])


@pytest.mark.parametrize(
    "bad_content",
    [
        "",
        "{invalid json",
        "[]",
        '{"schema_version": "1.0"}',
        '{"schema_version": "1.0", "products": "not-a-list"}',
    ],
)
def test_json_repo_rejects_corrupt_files(tmp_path: Path, bad_content: str) -> None:
    target = tmp_path / "bad.json"
    target.write_text(bad_content, encoding="utf-8")
    with pytest.raises(JSONStorageError):
        JsonProductRepository(target)


def test_json_repo_chains_invalid_record_error(tmp_path: Path) -> None:
    target = tmp_path / "bad_record.json"
    target.write_text(
        json.dumps({"schema_version": "1.0", "products": [{"sku": "ONLY-SKU"}]}),
        encoding="utf-8",
    )
    with pytest.raises(JSONStorageError) as exc_info:
        JsonProductRepository(target)
    assert isinstance(exc_info.value.__cause__, PersistenceError)
    assert exc_info.value.record_index == 0


def test_json_repo_rejects_duplicate_skus_in_file(tmp_path: Path) -> None:
    target = tmp_path / "dup.json"
    repo = JsonProductRepository(target)
    repo.add(_sample_products()[0])
    payload = json.loads(target.read_text(encoding="utf-8"))
    payload["products"].append(dict(payload["products"][0]))
    target.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(JSONStorageError) as exc_info:
        JsonProductRepository(target)
    assert "Duplicate SKU" in str(exc_info.value)


def test_json_repo_rolls_back_cache_on_write_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "inventory.json"
    repo = JsonProductRepository(target)
    samples = _sample_products()
    repo.add(samples[0])
    original_content = target.read_text(encoding="utf-8")

    def fail_replace(self: Path, dst: Path) -> Path:
        raise OSError("disk full")

    monkeypatch.setattr(Path, "replace", fail_replace)

    with pytest.raises(JSONStorageError) as exc_info:
        repo.add(samples[1])
    assert isinstance(exc_info.value.__cause__, OSError)

    assert not repo.exists(samples[1].sku)
    assert target.read_text(encoding="utf-8") == original_content
    assert not target.with_suffix(".json.tmp").exists()


def test_json_repo_reports_temp_cleanup_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "inventory.json"
    repo = JsonProductRepository(target)

    def fail_replace(self: Path, dst: Path) -> Path:
        raise OSError("disk full")

    def fail_unlink(self: Path, missing_ok: bool = False) -> None:
        raise PermissionError("temp file locked")

    monkeypatch.setattr(Path, "replace", fail_replace)
    monkeypatch.setattr(Path, "unlink", fail_unlink)

    with pytest.raises(JSONStorageError) as exc_info:
        repo.add(_sample_products()[0])
    assert "temporary file" in str(exc_info.value)
    assert isinstance(exc_info.value.__cause__, PermissionError)


def test_json_repo_wraps_os_error_on_read(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "unreadable.json"
    target.write_text("{}", encoding="utf-8")

    def fail_read(self: Path, encoding: str = "utf-8") -> str:
        raise PermissionError("access denied")

    monkeypatch.setattr(Path, "read_text", fail_read)

    with pytest.raises(JSONStorageError) as exc_info:
        JsonProductRepository(target)
    assert isinstance(exc_info.value.__cause__, PermissionError)
