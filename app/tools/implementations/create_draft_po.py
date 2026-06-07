"""
create_draft_po — creates a draft purchase order.

This is a *high-risk* tool: the harness's approval boundary must verify
that policy checks have passed before allowing execution.
"""

from __future__ import annotations

import uuid


def create_draft_po(
    *,
    item_id: str,
    item_name: str,
    quantity: int,
    unit_price: float,
    department: str,
) -> dict:
    """
    Create a draft purchase order.

    Returns a dict compatible with ``CreateDraftPOOutput``.
    """
    po_id = f"PO-{uuid.uuid4().hex[:8].upper()}"
    estimated_total = quantity * unit_price

    return {
        "po_id": po_id,
        "item": item_name,
        "quantity": quantity,
        "unit_price": unit_price,
        "estimated_total": estimated_total,
        "department": department,
        "status": "DRAFT",
    }
