"""
Agent Harness — the core orchestrator for procurement approval runs.

This is the central abstraction layer that decouples business logic from the
API handler.  It is responsible for:

  1. Initialising run state
  2. Running prompt-injection guard
  3. Calling the planner (rule-based or LLM)
  4. Executing tools via the Tool Registry
  5. Validating tool input / output (delegated to the registry)
  6. Enforcing the approval boundary before high-risk tools
  7. Recording every tool call in the execution trace
  8. Producing and schema-validating the final structured output

The API layer simply calls ``harness.execute(request)`` and returns whatever
``AgentRunResponse`` comes back — it never touches business logic.
"""

from __future__ import annotations

import logging
from typing import Optional

from app.config import PLANNER_MODE
from app.guardrails.approval_boundary import check_approval_required
from app.guardrails.prompt_injection import check_prompt_injection
from app.harness.run_state import RunState
from app.planner.base import BasePlanner, PlannerOutput
from app.planner.llm_planner import LLMPlanner
from app.planner.rule_based_planner import RuleBasedPlanner
from app.schemas.request import AgentRunRequest
from app.schemas.response import (
    ActionType,
    AgentRunResponse,
    DraftPO,
    RiskLevel,
    RunStatus,
    ToolCallStatus,
)
from app.schemas.tool_schemas import (
    CheckPolicyInput,
    CheckPolicyOutput,
    CreateDraftPOInput,
    CreateDraftPOOutput,
    LookupCatalogInput,
    LookupCatalogOutput,
    SubmitToERPInput,
    SubmitToERPOutput,
)
from app.tools.registry import ToolRegistry, ToolValidationError

logger = logging.getLogger(__name__)


class AgentHarness:
    """
    Orchestrates a single procurement approval run.

    Usage::

        harness = AgentHarness()
        response = harness.execute(request)
    """

    def __init__(self, planner_mode: Optional[str] = None) -> None:
        # Select planner based on config (supports runtime override)
        mode = planner_mode or PLANNER_MODE
        self._planner: BasePlanner = (
            LLMPlanner() if mode == "llm" else RuleBasedPlanner()
        )
        self._registry: ToolRegistry = self._build_registry()

        # In-memory stores for run lookup
        self._pending_runs: dict[str, RunState] = {}    # Awaiting approval
        self._completed_runs: dict[str, AgentRunResponse] = {}  # All finished runs

    # ─── Public API ─────────────────────────────────────────────────────────

    def execute(self, request: AgentRunRequest) -> AgentRunResponse:
        """
        Execute a full agent run for the given procurement request.

        This is the single entry-point that the API route calls.
        """
        state = RunState()
        logger.info("Run %s started for user=%s dept=%s",
                     state.run_id, request.user_id, request.department)

        try:
            self._run_pipeline(state, request)
        except Exception as exc:
            logger.exception("Run %s failed with error", state.run_id)
            state.status = RunStatus.FAILED
            state.action = ActionType.REJECT
            state.risk_level = RiskLevel.HIGH
            state.decision_reason = f"Internal error: {exc}"
            state.error = str(exc)

        state.finalise()
        response = self._build_response(state)
        self._completed_runs[response.run_id] = response
        return response

    def approve_run(self, run_id: str, approval: "ApprovalRequest") -> Optional[AgentRunResponse]:
        """
        Process a human reviewer's decision on a pending run.

        The reviewer can either approve (proceeds to create the PO) or
        reject (marks the run as rejected with the reviewer's reason).

        Returns the updated response, or None if the run_id is not found.
        """
        from app.schemas.request import ApprovalAction

        state = self._pending_runs.pop(run_id, None)
        if state is None:
            return None

        if approval.action == ApprovalAction.REJECT:
            # Human explicitly rejected the request
            state.status = RunStatus.REJECTED
            state.action = ActionType.REJECT
            state.requires_human_approval = False
            state.decision_reason = (
                f"Rejected by {approval.approver_id}."
                + (f" Reason: {approval.comment}" if approval.comment else "")
            )
            state.finalise()
            return self._build_response(state)

        # ── APPROVED — proceed to create the draft PO ───────────────────────
        pending = state.pending_approval_data
        if pending:
            try:
                po_output = self._registry.execute("create_draft_po", pending)
                state.record_tool_call(
                    "create_draft_po",
                    ToolCallStatus.SUCCESS,
                    input_params=pending,
                    output_data=po_output,
                )
                state.draft_po = DraftPO(
                    item=po_output["item"],
                    quantity=po_output["quantity"],
                    unit_price=po_output["unit_price"],
                    estimated_total=po_output["estimated_total"],
                    department=po_output["department"],
                )
                state.action = ActionType.CREATE_DRAFT_PO
                state.status = RunStatus.COMPLETED
                state.requires_human_approval = False
                state.decision_reason = (
                    f"Approved by {approval.approver_id}. Draft PO created."
                    + (f" Comment: {approval.comment}" if approval.comment else "")
                )
            except Exception as exc:
                state.status = RunStatus.FAILED
                state.decision_reason = f"Error creating PO after approval: {exc}"

        state.finalise()
        response = self._build_response(state)
        self._completed_runs[response.run_id] = response
        return response

    def get_run(self, run_id: str) -> Optional[AgentRunResponse]:
        """
        Look up a run by ID.

        Checks completed runs first, then pending runs.
        Returns None if the run is not found.
        """
        # Check completed runs
        if run_id in self._completed_runs:
            return self._completed_runs[run_id]

        # Check pending (awaiting approval) runs
        if run_id in self._pending_runs:
            state = self._pending_runs[run_id]
            return self._build_response(state)

        return None

    # ─── Pipeline Steps ─────────────────────────────────────────────────────

    def _run_pipeline(self, state: RunState, request: AgentRunRequest) -> None:
        """Execute the full agent pipeline: guard → plan → tools → decide."""

        # ── Step 1: Prompt Injection Guard ──────────────────────────────────
        injection_result = check_prompt_injection(request.message)
        if not injection_result.is_safe:
            logger.warning("Run %s: injection detected — %s",
                           state.run_id, injection_result.reason)
            state.status = RunStatus.REJECTED
            state.action = ActionType.REJECT
            state.risk_level = RiskLevel.CRITICAL
            state.requires_human_approval = True
            state.decision_reason = injection_result.reason
            return

        # ── Step 2: Plan (extract intent) ───────────────────────────────────
        plan = self._planner.plan(request.message, request.department)
        logger.info("Run %s: planner output — item=%s qty=%s budget=%s missing=%s",
                     state.run_id, plan.item_name, plan.quantity,
                     plan.budget_limit, plan.missing_fields)

        # ── Step 3: Check for missing information ───────────────────────────
        if plan.missing_fields:
            state.status = RunStatus.COMPLETED
            state.action = ActionType.ASK_CLARIFICATION
            state.risk_level = RiskLevel.LOW
            state.requires_human_approval = False
            state.decision_reason = (
                f"Missing required information: {', '.join(plan.missing_fields)}. "
                "Please provide more details."
            )
            state.clarification_message = self._build_clarification(plan)
            return

        # ── Step 4: lookup_catalog ──────────────────────────────────────────
        catalog_result = self._execute_tool_safe(
            state, "lookup_catalog", {"item_name": plan.item_name}
        )
        if catalog_result is None or not catalog_result.get("found"):
            state.status = RunStatus.COMPLETED
            state.action = ActionType.ASK_CLARIFICATION
            state.risk_level = RiskLevel.LOW
            state.decision_reason = (
                f"Item '{plan.item_name}' not found in the catalog. "
                "Please verify the item name."
            )
            state.clarification_message = (
                f"Could not find '{plan.item_name}' in our catalog. "
                "Available items: Figma Enterprise Seat, MacBook Pro, Oracle License."
            )
            return

        catalog_item = catalog_result["item"]
        unit_price = catalog_item["unit_price"]
        total_amount = unit_price * plan.quantity

        # ── Step 5: check_policy ────────────────────────────────────────────
        policy_params = {
            "item_category": catalog_item["category"],
            "total_amount": total_amount,
            "department": request.department,
            "quantity": plan.quantity,
        }
        policy_result = self._execute_tool_safe(state, "check_policy", policy_params)

        # ── Step 6: Approval Boundary ───────────────────────────────────────
        approval = check_approval_required(
            item_category=catalog_item["category"],
            total_amount=total_amount,
            injection_detected=False,
        )

        if approval.requires_approval:
            logger.info("Run %s: approval required — %s",
                         state.run_id, "; ".join(approval.reasons))
            state.status = RunStatus.AWAITING_APPROVAL
            state.action = ActionType.NEED_HUMAN_APPROVAL
            state.risk_level = RiskLevel(approval.risk_level)
            state.requires_human_approval = True
            state.decision_reason = " | ".join(approval.reasons)

            # Stash the PO data so /approve can pick it up later
            po_params = {
                "item_id": catalog_item["id"],
                "item_name": catalog_item["name"],
                "quantity": plan.quantity,
                "unit_price": unit_price,
                "department": request.department,
            }
            state.pending_approval_data = po_params
            state.record_tool_call(
                "create_draft_po",
                ToolCallStatus.BLOCKED,
                input_params=po_params,
                error="Blocked by approval boundary.",
            )

            # Store for later approval
            self._pending_runs[state.run_id] = state
            return

        # ── Step 7: Budget check from policy result ─────────────────────────
        if policy_result and not policy_result.get("budget_sufficient", True):
            state.status = RunStatus.COMPLETED
            state.action = ActionType.NEED_HUMAN_APPROVAL
            state.risk_level = RiskLevel.HIGH
            state.requires_human_approval = True
            state.decision_reason = (
                f"Insufficient budget: department '{request.department}' "
                f"has ${policy_result.get('remaining_budget', 0):,.2f} remaining "
                f"but the request totals ${total_amount:,.2f}."
            )
            return

        # ── Step 8: Create Draft PO ─────────────────────────────────────────
        po_params = {
            "item_id": catalog_item["id"],
            "item_name": catalog_item["name"],
            "quantity": plan.quantity,
            "unit_price": unit_price,
            "department": request.department,
        }
        po_result = self._execute_tool_safe(state, "create_draft_po", po_params)

        if po_result:
            # Check budget limit if specified by the user
            if plan.budget_limit and total_amount > plan.budget_limit:
                state.status = RunStatus.COMPLETED
                state.action = ActionType.NEED_HUMAN_APPROVAL
                state.risk_level = RiskLevel.MEDIUM
                state.requires_human_approval = True
                state.decision_reason = (
                    f"Estimated total ${total_amount:,.2f} exceeds the "
                    f"requested budget of ${plan.budget_limit:,.2f}."
                )
                return

            state.status = RunStatus.COMPLETED
            state.action = ActionType.CREATE_DRAFT_PO
            state.risk_level = RiskLevel.LOW
            state.requires_human_approval = False
            state.decision_reason = (
                "The request matches policy and is within budget."
            )
            state.draft_po = DraftPO(
                item=po_result["item"],
                quantity=po_result["quantity"],
                unit_price=po_result["unit_price"],
                estimated_total=po_result["estimated_total"],
                department=po_result["department"],
            )

    # ─── Tool Execution Helper ──────────────────────────────────────────────

    def _execute_tool_safe(
        self,
        state: RunState,
        tool_name: str,
        params: dict,
    ) -> Optional[dict]:
        """
        Execute a tool through the registry, recording the result in the
        run state regardless of success or failure.
        """
        try:
            result = self._registry.execute(tool_name, params)
            state.record_tool_call(
                tool_name,
                ToolCallStatus.SUCCESS,
                input_params=params,
                output_data=result,
            )
            return result
        except ToolValidationError as exc:
            logger.error("Tool validation error: %s", exc)
            state.record_tool_call(
                tool_name,
                ToolCallStatus.FAILED,
                input_params=params,
                error=str(exc),
            )
            return None
        except Exception as exc:
            logger.error("Tool execution error: %s", exc)
            state.record_tool_call(
                tool_name,
                ToolCallStatus.FAILED,
                input_params=params,
                error=str(exc),
            )
            return None

    # ─── Helpers ────────────────────────────────────────────────────────────

    @staticmethod
    def _build_clarification(plan: PlannerOutput) -> str:
        """Build a human-readable clarification request."""
        parts = ["I need more information to process your request:"]
        if "item_name" in plan.missing_fields:
            parts.append("- What item would you like to purchase?")
        if "quantity" in plan.missing_fields:
            parts.append("- How many units do you need?")
        return "\n".join(parts)

    @staticmethod
    def _build_response(state: RunState) -> AgentRunResponse:
        """
        Build the final ``AgentRunResponse`` from the run state.

        This pass through Pydantic validation ensures the output schema
        is always correct before reaching the client.
        """
        return AgentRunResponse(
            run_id=state.run_id,
            status=state.status,
            decision=state.build_decision(),
            draft_po=state.draft_po,
            tool_calls=state.tool_calls,
            clarification_message=state.clarification_message,
        )

    @staticmethod
    def _build_registry() -> ToolRegistry:
        """Create and populate the tool registry with all available tools."""
        from app.tools.implementations.check_policy import check_policy
        from app.tools.implementations.create_draft_po import create_draft_po
        from app.tools.implementations.lookup_catalog import lookup_catalog
        from app.tools.implementations.submit_to_erp import submit_to_erp
        from app.tools.registry import ToolDefinition

        registry = ToolRegistry()

        registry.register(ToolDefinition(
            name="lookup_catalog",
            description="Search the product catalog by item name or alias.",
            function=lookup_catalog,
            input_schema=LookupCatalogInput,
            output_schema=LookupCatalogOutput,
            risk_level="LOW",
            requires_approval=False,
        ))

        registry.register(ToolDefinition(
            name="check_policy",
            description="Check procurement policies and budget constraints.",
            function=check_policy,
            input_schema=CheckPolicyInput,
            output_schema=CheckPolicyOutput,
            risk_level="LOW",
            requires_approval=False,
        ))

        registry.register(ToolDefinition(
            name="create_draft_po",
            description="Create a draft purchase order.",
            function=create_draft_po,
            input_schema=CreateDraftPOInput,
            output_schema=CreateDraftPOOutput,
            risk_level="HIGH",
            requires_approval=True,
        ))

        registry.register(ToolDefinition(
            name="submit_to_erp",
            description="Submit a draft PO to the ERP system.",
            function=submit_to_erp,
            input_schema=SubmitToERPInput,
            output_schema=SubmitToERPOutput,
            risk_level="HIGH",
            requires_approval=True,
        ))

        return registry
