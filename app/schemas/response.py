"""
Response schemas for the Agent Run API.

Every field returned by the harness is validated through these models before
being serialised to the client, guaranteeing schema correctness.
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


# ─── Enums ──────────────────────────────────────────────────────────────────────

class RunStatus(str, Enum):
    """Overall status of an agent run."""
    COMPLETED = "COMPLETED"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    REJECTED = "REJECTED"
    FAILED = "FAILED"


class ActionType(str, Enum):
    """Decision actions the agent can take."""
    CREATE_DRAFT_PO = "CREATE_DRAFT_PO"
    NEED_HUMAN_APPROVAL = "NEED_HUMAN_APPROVAL"
    ASK_CLARIFICATION = "ASK_CLARIFICATION"
    REJECT = "REJECT"


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ToolCallStatus(str, Enum):
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"
    BLOCKED = "blocked"


# ─── Sub-models ─────────────────────────────────────────────────────────────────

class Decision(BaseModel):
    """The agent's decision about the procurement request."""
    action: ActionType
    risk_level: RiskLevel
    requires_human_approval: bool
    reason: str


class DraftPO(BaseModel):
    """A draft purchase order created by the agent."""
    item: str
    quantity: int = Field(..., gt=0)
    unit_price: float = Field(..., gt=0)
    estimated_total: float = Field(..., gt=0)
    department: str
    currency: str = "USD"


class ToolCallRecord(BaseModel):
    """Record of a single tool invocation during the run."""
    tool: str
    status: ToolCallStatus
    input_params: Optional[dict] = None
    output_data: Optional[dict] = None
    error: Optional[str] = None


# ─── Top-level Response ─────────────────────────────────────────────────────────

class AgentRunResponse(BaseModel):
    """
    Structured output returned by POST /agent/run.

    This model is validated by Pydantic before serialisation, ensuring every
    response conforms to a predictable schema that downstream systems can
    consume reliably.
    """
    run_id: str
    status: RunStatus
    decision: Decision
    draft_po: Optional[DraftPO] = None
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    clarification_message: Optional[str] = None
