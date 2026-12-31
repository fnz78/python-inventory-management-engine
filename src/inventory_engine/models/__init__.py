"""Domain models for the inventory management engine."""

from inventory_engine.models.base import Product, normalize_sku
from inventory_engine.models.digital import DigitalProduct
from inventory_engine.models.perishable import PerishableProduct
from inventory_engine.models.physical import PhysicalProduct

__all__ = [
    "DigitalProduct",
    "PerishableProduct",
    "PhysicalProduct",
    "Product",
    "normalize_sku",
]
