"""Repository abstractions and persistence implementations."""

from inventory_engine.repositories.base import ProductRepository
from inventory_engine.repositories.base_repository import BaseRepository
from inventory_engine.repositories.csv_repo import CSV_COLUMNS, CsvProductRepository
from inventory_engine.repositories.csv_repository import CSVRepository
from inventory_engine.repositories.file_repo import FileProductRepository
from inventory_engine.repositories.json_repo import (
    JSON_SCHEMA_VERSION,
    JsonProductRepository,
)
from inventory_engine.repositories.json_repository import JSONRepository
from inventory_engine.repositories.memory_repo import InMemoryProductRepository
from inventory_engine.repositories.serializers import ProductSerializer

__all__ = [
    "CSV_COLUMNS",
    "JSON_SCHEMA_VERSION",
    "BaseRepository",
    "CSVRepository",
    "CsvProductRepository",
    "FileProductRepository",
    "InMemoryProductRepository",
    "JSONRepository",
    "JsonProductRepository",
    "ProductRepository",
    "ProductSerializer",
]
