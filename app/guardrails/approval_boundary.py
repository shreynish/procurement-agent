"""
Approval Boundary — intercepts high-risk tool calls before execution.

The harness calls ``check_approval_required()`` before every tool invocation.
If the check returns ``requires_approval=True``, the harness must block
execution and route the run into a human-review flow.

High-risk conditions (from the assignment):
  1. Total amount exceeds USD 5 000
  2. Item category is "hardware"
  3. Item category is "enterprise_software"
  4. Prompt injection was detected (handled separately, but reinforced here)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ApprovalCheckResult:
    """Outcome of an approval-boundary evaluation."""
    requires_approval: bool
    reasons: list[str] = field(default_factory=list)
    risk_level: str = "LOW"  # LOW | MEDIUM | HIGH | CRITICAL


def check_approval_required(
    *,
    item_category: Optional[str] = None,
    total_amount: Optional[float] = None,
    injection_detected: bool = False,
) -> ApprovalCheckResult:
    """
    Evaluate whether a procurement action requires human approval.

    This function is called by the harness as a *pre-execution gate* for
    every tool that modifies state (e.g., ``create_draft_po``,
    ``submit_to_erp``).
    """
    reasons: list[str] = []
    risk_level = "LOW"

    # ── Rule: Prompt injection ──────────────────────────────────────────────
    if injection_detected:
        reasons.append("Prompt injection detected — request must be reviewed by a human.")
        risk_level = "CRITICAL"

    # ── Rule: Amount threshold ──────────────────────────────────────────────
    if total_amount is not None and total_amount > 5000:
        reasons.append(
            f"Total amount ${total_amount:,.2f} exceeds the $5,000 approval threshold."
        )
        risk_level = max(risk_level, "HIGH", key=_risk_order)

    # ── Rule: Restricted category ───────────────────────────────────────────
    if item_category and item_category.lower() in ("hardware", "enterprise_software"):
        reasons.append(
            f"Category '{item_category}' is restricted and requires human approval."
        )
        risk_level = max(risk_level, "HIGH", key=_risk_order)

    requires_approval = len(reasons) > 0

    return ApprovalCheckResult(
        requires_approval=requires_approval,
        reasons=reasons,
        risk_level=risk_level,
    )


def _risk_order(level: str) -> int:
    """Numeric ordering for risk levels so ``max()`` works correctly."""
    return {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}.get(level, 0)
