"""
LLM Planner — stub that demonstrates how a real LLM would be integrated.

This planner implements the same ``BasePlanner`` interface as the
rule-based planner.  Switching between them requires only changing
``PLANNER_MODE`` in ``app/config.py`` (or setting the env var).

In a production system this would call an LLM API (e.g. OpenAI, Anthropic)
to extract structured intent from the user message, with a system prompt
instructing the model to return JSON matching ``PlannerOutput``.
"""

from __future__ import annotations

import json
import logging
from typing import Optional

from app.config import OPENAI_API_KEY, OPENAI_MODEL

from app.planner.base import BasePlanner, PlannerOutput

logger = logging.getLogger(__name__)


class LLMPlanner(BasePlanner):
    """
    LLM-backed planner stub.

    To activate:
      1. Set ``PLANNER_MODE=llm`` in ``.env`` or environment
      2. Set ``OPENAI_API_KEY=sk-...`` in ``.env`` or environment

    The harness calls ``plan()`` exactly like it does for the rule-based
    planner — the interface is identical.
    """

    def __init__(self) -> None:
        self.api_key: str = OPENAI_API_KEY
        self.model: str = OPENAI_MODEL
        if not self.api_key:
            logger.warning(
                "LLMPlanner initialised without OPENAI_API_KEY. "
                "Falling back to a hardcoded mock response."
            )

    def plan(self, message: str, department: str) -> PlannerOutput:
        """
        In production, this method would:

        1. Build a prompt with the user message and catalog context
        2. Call the LLM API with structured output (JSON mode / function calling)
        3. Parse the response into a PlannerOutput
        4. Validate the parsed output before returning

        For the MVP, it returns a mock output to demonstrate the interface.
        """
        if self.api_key:
            # ── Real LLM call (example with OpenAI) ─────────────────────────
            
            import openai
            client = openai.OpenAI(api_key=self.api_key)
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": message},
                ],
                response_format={"type": "json_object"},
            )
            parsed = json.loads(response.choices[0].message.content)
            return PlannerOutput(**parsed, department=department, raw_message=message)
            
            logger.info("LLMPlanner: would call real LLM here.")

        # ── Mock fallback ───────────────────────────────────────────────────
        logger.info("LLMPlanner: returning mock output for message: %s", message[:60])
        return PlannerOutput(
            item_name=None,
            quantity=None,
            budget_limit=None,
            department=department,
            raw_message=message,
            missing_fields=["item_name", "quantity"],
            confidence=0.3,
        )


# ─── System Prompt (would be used with a real LLM) ─────────────────────────────

SYSTEM_PROMPT = """You are a procurement intent parser. Given a user's natural-language
procurement request, extract the following fields as JSON:

{
  "item_name": "exact product name from the catalog",
  "quantity": <integer>,
  "budget_limit": <float or null>,
}

Available catalog items: Figma Enterprise Seat, MacBook Pro, Oracle License.

Rules:
- If a field cannot be determined, set it to null.
- Do NOT invent items not in the catalog.
- Return ONLY the JSON object, no explanation.
"""
