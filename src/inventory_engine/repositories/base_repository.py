"""Abstract base repository defining the polymorphic save/load persistence interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from pathlib import Path

from inventory_engine.models.base import Product


class BaseRepository(ABC):
    """Defines a common storage interface for saving and loading Product collections."""

    def __init__(self, file_path: str | Path) -> None:
        self._file_path = Path(file_path)

    @property
    def file_path(self) -> Path:
        """Path to the backing storage file."""
        return self._file_path

    @abstractmethod
    def save(self, products: Sequence[Product]) -> None:
        """Persist all products while preserving their concrete subclass types."""

    @abstractmethod
    def load(self) -> list[Product]:
        """Load all products with their concrete subclass types restored.

        Returns an empty list when the backing file does not exist yet.
        """
