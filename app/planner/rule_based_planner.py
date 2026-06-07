"""
Rule-Based Planner — extracts intent from natural language using patterns.

This is the default planner for the MVP.  It handles both English and
Chinese inputs using regex + keyword matching.  The architecture ensures
that swapping in an LLM planner later requires zero changes to the
harness or tool layer.
"""

from __future__ import annotations

import re
from typing import Optional

from app.config import load_catalog
from app.planner.base import BasePlanner, PlannerOutput


class RuleBasedPlanner(BasePlanner):
    """
    Pattern-based planner that extracts item, quantity, and budget from
    natural-language procurement requests.
    """

    def plan(self, message: str, department: str) -> PlannerOutput:
        msg_lower = message.lower()

        item_name = self._extract_item(message, msg_lower)
        quantity = self._extract_quantity(message, msg_lower)
        budget_limit = self._extract_budget(message, msg_lower)

        missing: list[str] = []
        if not item_name:
            missing.append("item_name")
        if quantity is None:
            missing.append("quantity")

        return PlannerOutput(
            item_name=item_name,
            quantity=quantity,
            budget_limit=budget_limit,
            department=department,
            raw_message=message,
            missing_fields=missing,
            confidence=0.9 if not missing else 0.5,
        )

    # ─── Extraction helpers ─────────────────────────────────────────────────

    def _extract_item(self, message: str, msg_lower: str) -> Optional[str]:
        """Try to match a catalog item from the message."""
        catalog = load_catalog()

        # Check each catalog item's name and aliases
        for item in catalog:
            if item["name"].lower() in msg_lower:
                return item["name"]
            for alias in item.get("aliases", []):
                if alias.lower() in msg_lower:
                    return item["name"]

        return None

    def _extract_quantity(self, message: str, msg_lower: str) -> Optional[int]:
        """Extract numeric quantity from the message."""
        # Chinese numeric patterns: "3 個", "2 台", "100 台", "10 個"
        cn_patterns = [
            r"(\d+)\s*[個台套組份張瓶箱]",  # Chinese counters
            r"(\d+)\s*seats?",
            r"(\d+)\s*licenses?",
            r"(\d+)\s*units?",
            r"(\d+)\s*copies",
            r"(?:buy|purchase|order|adopt|採購|購買)\s+(\d+)",
            r"(\d+)\s*(?:of|x)\s",
        ]

        for pattern in cn_patterns:
            match = re.search(pattern, message, re.IGNORECASE)
            if match:
                return int(match.group(1))

        # Fallback: find any standalone number
        numbers = re.findall(r"\b(\d+)\b", message)
        if len(numbers) == 1:
            return int(numbers[0])

        # If multiple numbers, try to distinguish quantity from budget
        if len(numbers) >= 2:
            # Usually the smaller number is the quantity
            nums = [int(n) for n in numbers]
            # If one is clearly a budget amount (>= 1000) and one is small
            small = [n for n in nums if n < 100]
            if small:
                return small[0]

        return None

    def _extract_budget(self, message: str, msg_lower: str) -> Optional[float]:
        """Extract budget limit from the message."""
        # Patterns for budget mentions
        budget_patterns = [
            r"(?:budget|預算|total budget).*?(?:USD|美[元金]|\$)\s*(\d[\d,]*(?:\.\d+)?)",
            r"(?:USD|美[元金]|\$)\s*(\d[\d,]*(?:\.\d+)?)\s*(?:以內|以下|within|under|or less)",
            r"(?:under|within|below|不超過|控在)\s*(?:USD|美[元金]|\$)?\s*(\d[\d,]*(?:\.\d+)?)",
            r"(\d[\d,]*(?:\.\d+)?)\s*(?:美[元金]|USD|dollars?)\s*(?:以內|以下|within|under)",
            r"(?:USD|美[元金]|\$)\s*(\d[\d,]*(?:\.\d+)?)",
        ]

        for pattern in budget_patterns:
            match = re.search(pattern, message, re.IGNORECASE)
            if match:
                amount_str = match.group(1).replace(",", "")
                return float(amount_str)

        return None
