"""
lookup_catalog — searches the product catalog by item name / alias.

This tool is stateless: it receives a search term, scans the fixture
catalog, and returns the first matching item (or a "not found" result).
"""

from __future__ import annotations

from app.config import load_catalog


def lookup_catalog(*, item_name: str) -> dict:
    """
    Search the catalog for an item matching *item_name*.

    The search is case-insensitive and checks both the ``name`` field and
    every entry in ``aliases``.

    Returns a dict compatible with ``LookupCatalogOutput``.
    """
    catalog = load_catalog()
    query = item_name.strip().lower()

    for item in catalog:
        # Check exact name match
        if query == item["name"].lower():
            return {"found": True, "item": item}

        # Check aliases
        for alias in item.get("aliases", []):
            if query == alias.lower():
                return {"found": True, "item": item}

    # Partial / fuzzy match fallback (simple substring)
    for item in catalog:
        if query in item["name"].lower():
            return {"found": True, "item": item}
        for alias in item.get("aliases", []):
            if query in alias.lower():
                return {"found": True, "item": item}

    return {"found": False, "item": None}
