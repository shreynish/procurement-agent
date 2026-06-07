"""
Per-tool Pydantic input / output schemas.

Every tool registered in the ToolRegistry declares its own input and output
models.  The registry validates incoming parameters against the input model
*before* executing the tool, and wraps the return value into the output
model, ensuring the planner / LLM cannot pass garbage into a tool.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


# ═══════════════════════════════════════════════════════════════════════════════
# lookup_catalog
# ═══════════════════════════════════════════════════════════════════════════════

class CatalogItem(BaseModel):
    """A single catalog entry."""
    id: str
    name: str
    aliases: list[str]
    unit_price: float
    category: str


class LookupCatalogInput(BaseModel):
    """Input for the lookup_catalog tool."""
    item_name: str = Field(
        ...,
        min_length=1,
        description="Name or alias of the item to search for.",
    )


class LookupCatalogOutput(BaseModel):
    """Output of the lookup_catalog tool."""
    found: bool
    item: Optional[CatalogItem] = None


# ═══════════════════════════════════════════════════════════════════════════════
# check_policy
# ═══════════════════════════════════════════════════════════════════════════════

class PolicyViolation(BaseModel):
    """A single policy violation detected."""
    policy_id: str
    description: str
    severity: str = "HIGH"


class CheckPolicyInput(BaseModel):
    """Input for the check_policy tool."""
    item_category: str = Field(..., description="Category of the item (software, hardware, enterprise_software).")
    total_amount: float = Field(..., ge=0, description="Total estimated cost in USD.")
    department: str = Field(..., min_length=1, description="Requesting department.")
    quantity: int = Field(..., gt=0, description="Number of units requested.")


class CheckPolicyOutput(BaseModel):
    """Output of the check_policy tool."""
    approved: bool
    violations: list[PolicyViolation] = Field(default_factory=list)
    requires_human_approval: bool = False
    remaining_budget: Optional[float] = None
    budget_sufficient: bool = True


# ═══════════════════════════════════════════════════════════════════════════════
# create_draft_po
# ═══════════════════════════════════════════════════════════════════════════════

class CreateDraftPOInput(BaseModel):
    """Input for the create_draft_po tool."""
    item_id: str = Field(..., min_length=1)
    item_name: str = Field(..., min_length=1)
    quantity: int = Field(..., gt=0)
    unit_price: float = Field(..., gt=0)
    department: str = Field(..., min_length=1)


class CreateDraftPOOutput(BaseModel):
    """Output of the create_draft_po tool."""
    po_id: str
    item: str
    quantity: int
    unit_price: float
    estimated_total: float
    department: str
    status: str = "DRAFT"


# ═══════════════════════════════════════════════════════════════════════════════
# submit_to_erp  (bonus)
# ═══════════════════════════════════════════════════════════════════════════════

class SubmitToERPInput(BaseModel):
    """Input for the submit_to_erp tool."""
    po_id: str = Field(..., min_length=1, description="Draft PO ID to submit.")
    approved: bool = Field(..., description="Whether human approval has been granted.")


class SubmitToERPOutput(BaseModel):
    """Output of the submit_to_erp tool."""
    erp_reference: str
    submitted: bool
    message: str
