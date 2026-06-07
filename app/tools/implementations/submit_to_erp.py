"""
submit_to_erp — submits a draft PO to the ERP system (mock / bonus).

This tool MUST NOT be called before human approval is confirmed.
The approval boundary enforces this invariant.
"""

from __future__ import annotations

import uuid


def submit_to_erp(*, po_id: str, approved: bool) -> dict:
    """
    Submit a draft PO to the ERP system.

    The harness must guarantee that ``approved`` is True before this tool
    is invoked.  If called with ``approved=False``, the tool returns
    a failure response rather than silently proceeding.

    Returns a dict compatible with ``SubmitToERPOutput``.
    """
    if not approved:
        return {
            "erp_reference": "",
            "submitted": False,
            "message": "Cannot submit to ERP: human approval has not been granted.",
        }

    erp_ref = f"ERP-{uuid.uuid4().hex[:8].upper()}"
    return {
        "erp_reference": erp_ref,
        "submitted": True,
        "message": f"PO {po_id} submitted to ERP successfully. Reference: {erp_ref}.",
    }
