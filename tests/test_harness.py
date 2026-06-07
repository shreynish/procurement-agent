"""
Unit tests for the Agent Harness.
"""

import pytest

from app.harness.agent_harness import AgentHarness
from app.schemas.request import AgentRunRequest
from app.schemas.response import ActionType, RunStatus


class TestAgentHarness:
    """Tests for the AgentHarness orchestrator."""

    def setup_method(self):
        self.harness = AgentHarness(planner_mode="rule_based")

    def test_harness_initialises(self):
        assert self.harness is not None

    def test_execute_returns_response(self):
        request = AgentRunRequest(
            user_id="u_test",
            department="marketing",
            message="Buy 3 Figma Enterprise seats, budget under 3000 USD.",
        )
        response = self.harness.execute(request)
        assert response.run_id is not None
        assert response.status is not None
        assert response.decision is not None

    def test_response_has_tool_calls(self):
        request = AgentRunRequest(
            user_id="u_test",
            department="marketing",
            message="Buy 3 Figma Enterprise seats, budget under 3000 USD.",
        )
        response = self.harness.execute(request)
        assert len(response.tool_calls) > 0

    def test_run_id_is_unique(self):
        request = AgentRunRequest(
            user_id="u_test",
            department="marketing",
            message="Buy 1 Figma seat.",
        )
        r1 = self.harness.execute(request)
        r2 = self.harness.execute(request)
        assert r1.run_id != r2.run_id
