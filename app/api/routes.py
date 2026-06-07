"""
API routes — thin HTTP handlers that delegate to the Agent Harness.

The routes intentionally contain no business logic.  They validate the
incoming HTTP request (via Pydantic), pass it to the harness, and return
whatever structured response the harness produces.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.harness.agent_harness import AgentHarness
from app.schemas.request import AgentRunRequest, ApprovalRequest
from app.schemas.response import AgentRunResponse

router = APIRouter(prefix="/agent", tags=["Agent"])

# Single harness instance shared across requests.
# In production you'd scope this per-request or use dependency injection.
_harness = AgentHarness()


@router.post("/run", response_model=AgentRunResponse)
async def create_agent_run(request: AgentRunRequest) -> AgentRunResponse:
    """
    Execute a procurement approval agent run.

    Accepts a natural-language procurement request and returns a structured
    decision (create PO, require approval, ask for clarification, or reject).
    """
    return _harness.execute(request)


@router.get("/runs/{run_id}", response_model=AgentRunResponse)
async def get_run_status(run_id: str) -> AgentRunResponse:
    """
    Check the status of an agent run.

    Returns the full run response including status, decision, tool calls,
    and draft PO (if created). Works for completed, pending, and rejected runs.
    """
    result = _harness.get_run(run_id)
    if result is None:
        raise HTTPException(
            status_code=404,
            detail=f"Run '{run_id}' not found.",
        )
    return result


@router.post("/runs/{run_id}/approve", response_model=AgentRunResponse)
async def approve_run(run_id: str, approval: ApprovalRequest) -> AgentRunResponse:
    """
    Process a human reviewer's decision on a pending run.

    The reviewer provides:
    - **approver_id**: who is making the decision
    - **action**: "approve" or "reject"
    - **comment**: optional reason for the decision

    If approved, the harness proceeds to create the draft PO.
    If rejected, the run is marked as REJECTED with the reviewer's reason.
    """
    result = _harness.approve_run(run_id, approval)
    if result is None:
        raise HTTPException(
            status_code=404,
            detail=f"Run '{run_id}' not found or not awaiting approval.",
        )
    return result
