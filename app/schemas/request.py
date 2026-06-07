"""
Request schemas for the Agent Run API.
"""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class AgentRunRequest(BaseModel):
    """Payload for POST /agent/run."""

    user_id: str = Field(
        ...,
        min_length=1,
        description="Unique identifier of the requesting user.",
        examples=["u_001"],
    )
    department: str = Field(
        ...,
        min_length=1,
        description="Department making the procurement request.",
        examples=["marketing"],
    )
    message: str = Field(
        ...,
        min_length=1,
        description="Natural-language procurement request.",
        examples=[
            "Please buy 3 Figma Enterprise seats for the marketing department, "
            "keeping the total budget under USD 3000."
        ],
    )


class ApprovalAction(str, Enum):
    """Actions a human reviewer can take."""
    APPROVE = "approve"
    REJECT = "reject"


class ApprovalRequest(BaseModel):
    """Payload for POST /agent/runs/{run_id}/approve — the human reviewer's input."""

    approver_id: str = Field(
        ...,
        min_length=1,
        description="ID of the human reviewer performing the approval.",
        examples=["approver_001"],
    )
    action: ApprovalAction = Field(
        ...,
        description="Whether to approve or reject the pending run.",
        examples=["approve"],
    )
    comment: Optional[str] = Field(
        None,
        description="Optional comment from the reviewer explaining the decision.",
        examples=["Approved — within Q3 budget allocation."],
    )

