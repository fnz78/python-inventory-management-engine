"""Composition root and executable entrypoint (`python -m inventory_engine`)."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from inventory_engine.cli import InventoryCLI
from inventory_engine.exceptions import InventoryError
from inventory_engine.repositories import (
    CsvProductRepository,
    JsonProductRepository,
    ProductRepository,
)
from inventory_engine.services import InventoryService


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI startup argument parser."""
    parser = argparse.ArgumentParser(
        prog="inventory-engine",
        description="Interactive object-oriented inventory management engine.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "csv"),
        default="json",
        help="Persistence backend format (default: json).",
    )
    parser.add_argument(
        "--file",
        type=Path,
        default=None,
        help="Path to the inventory data file (default: data/inventory.<format>).",
    )
    return parser


def create_repository(fmt: str, file_path: Path) -> ProductRepository:
    """Instantiate the configured persistence repository."""
    if fmt == "csv":
        return CsvProductRepository(file_path)
    return JsonProductRepository(file_path)


def main(argv: Sequence[str] | None = None) -> int:
    """Wire dependencies and launch the interactive CLI."""
    args = build_parser().parse_args(argv)
    file_path = (
        args.file
        if args.file is not None
        else Path("data") / f"inventory.{args.format}"
    )
    try:
        repository = create_repository(args.format, file_path)
    except InventoryError as exc:
        print(f"[Startup Error] {exc.message}", file=sys.stderr)
        return 1

    service = InventoryService(repository)
    cli = InventoryCLI(service)
    cli.run()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
