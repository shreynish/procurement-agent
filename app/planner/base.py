"""
Base Planner Interface.

All planners (rule-based, LLM-backed, etc.) implement this abstract
interface so the harness can swap them without changing orchestration logic.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class PlannerOutput:
    """
    Structured output of the planner step.

    The planner parses the user's natural-language message and extracts
    the fields the downstream tools need.  If critical fields are missing,
    ``missing_fields`` is populated and the harness will respond with
    ``ASK_CLARIFICATION``.
    """
    item_name: Optional[str] = None
    quantity: Optional[int] = None
    budget_limit: Optional[float] = None
    department: Optional[str] = None
    raw_message: str = ""

    # If the planner could not extract enough information
    missing_fields: list[str] = field(default_factory=list)

    # Confidence score (0–1) — useful for LLM planners
    confidence: float = 1.0


class BasePlanner(ABC):
    """Abstract planner that the harness depends on."""

    @abstractmethod
    def plan(self, message: str, department: str) -> PlannerOutput:
        """
        Parse a natural-language procurement request.

        Parameters
        ----------
        message : str
            The user's free-text request (may be in any language).
        department : str
            The department provided in the API request.

        Returns
        -------
        PlannerOutput
            Extracted intent with item name, quantity, budget, etc.
        """
        ...
