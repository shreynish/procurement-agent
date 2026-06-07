"""
check_policy — evaluates a procurement request against company policies and budgets.

Returns policy violations and whether human approval is required.
"""

from __future__ import annotations

from app.config import load_policies, load_budgets


def check_policy(
    *,
    item_category: str,
    total_amount: float,
    department: str,
    quantity: int,
) -> dict:
    """
    Evaluate a procurement request against company policies and budgets.

    Checks:
    1. Whether the total amount exceeds the approval threshold.
    2. Whether the item category is restricted (hardware, enterprise_software).
    3. Whether the department has sufficient remaining budget.

    Returns a dict compatible with ``CheckPolicyOutput``.
    """
    policies = load_policies()
    budgets = load_budgets()

    violations: list[dict] = []
    requires_human_approval = False

    # ── Rule 1: Amount threshold ────────────────────────────────────────────
    threshold = policies.get("approval_threshold_usd", 5000)
    if total_amount > threshold:
        violations.append({
            "policy_id": "policy_001",
            "description": f"Total amount ${total_amount:,.2f} exceeds the "
                           f"${threshold:,.2f} approval threshold.",
            "severity": "HIGH",
        })
        requires_human_approval = True

    # ── Rule 2: Restricted categories ───────────────────────────────────────
    restricted = policies.get("restricted_categories", [])
    if item_category.lower() in [c.lower() for c in restricted]:
        matching_policy = "policy_002" if item_category.lower() == "hardware" else "policy_003"
        violations.append({
            "policy_id": matching_policy,
            "description": f"Category '{item_category}' requires human approval.",
            "severity": "HIGH",
        })
        requires_human_approval = True

    # ── Rule 3: Budget check ────────────────────────────────────────────────
    dept_budget = budgets.get(department.lower(), {})
    remaining = dept_budget.get("remaining_budget_usd", 0)
    budget_sufficient = remaining >= total_amount

    if not budget_sufficient:
        violations.append({
            "policy_id": "budget_exceeded",
            "description": f"Department '{department}' remaining budget "
                           f"(${remaining:,.2f}) is insufficient for "
                           f"${total_amount:,.2f}.",
            "severity": "HIGH",
        })
        requires_human_approval = True

    approved = len(violations) == 0

    return {
        "approved": approved,
        "violations": violations,
        "requires_human_approval": requires_human_approval,
        "remaining_budget": remaining,
        "budget_sufficient": budget_sufficient,
    }
