"""
Run State — mutable state container for a single agent run.

Each invocation of ``POST /agent/run`` creates a fresh ``RunState``
instance that tracks everything that happened during the run:
tool calls, decisions, timing, errors, etc.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from app.schemas.response import (
    ActionType,
    Decision,
    DraftPO,
    RiskLevel,
    RunStatus,
    ToolCallRecord,
    ToolCallStatus,
)


@dataclass
class RunState:
    """
    Mutable state for a single agent run.

    Created at the start of the run and updated as the harness
    progresses through planner → tools → decision.
    """

    run_id: str = field(default_factory=lambda: f"run_{uuid.uuid4().hex[:12]}")
    status: RunStatus = RunStatus.COMPLETED
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None

    # Decision
    action: ActionType = ActionType.REJECT
    risk_level: RiskLevel = RiskLevel.LOW
    requires_human_approval: bool = False
    decision_reason: str = ""

    # Tool execution trace
    tool_calls: list[ToolCallRecord] = field(default_factory=list)

    # Draft PO (populated only on CREATE_DRAFT_PO)
    draft_po: Optional[DraftPO] = None

    # Clarification message (populated only on ASK_CLARIFICATION)
    clarification_message: Optional[str] = None

    # Error details
    error: Optional[str] = None

    # Approval state (for the bonus /approve endpoint)
    pending_approval_data: Optional[dict[str, Any]] = None

    def record_tool_call(
        self,
        tool_name: str,
        status: ToolCallStatus,
        input_params: Optional[dict] = None,
        output_data: Optional[dict] = None,
        error: Optional[str] = None,
    ) -> None:
        """Append a tool call to the execution trace."""
        self.tool_calls.append(
            ToolCallRecord(
                tool=tool_name,
                status=status,
                input_params=input_params,
                output_data=output_data,
                error=error,
            )
        )

    def finalise(self) -> None:
        """Mark the run as complete and record the timestamp."""
        self.completed_at = datetime.now(timezone.utc)

    def build_decision(self) -> Decision:
        """Build the Decision sub-model from current state."""
        return Decision(
            action=self.action,
            risk_level=self.risk_level,
            requires_human_approval=self.requires_human_approval,
            reason=self.decision_reason,
        )
