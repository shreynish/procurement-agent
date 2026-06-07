"""
Tool Registry — central registration, validation, and dispatch for all tools.

Every tool is registered with:
  - a unique name
  - a callable function
  - a Pydantic input schema
  - a Pydantic output schema
  - a risk level (determines whether the approval boundary must intercept)

The registry validates tool input against its declared schema *before*
execution and wraps the result in the output schema, so malformed data from
the planner / LLM never reaches business logic.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Type

from pydantic import BaseModel, ValidationError

logger = logging.getLogger(__name__)


@dataclass
class ToolDefinition:
    """Metadata for a registered tool."""
    name: str
    description: str
    function: Callable[..., dict]
    input_schema: Type[BaseModel]
    output_schema: Type[BaseModel]
    risk_level: str = "LOW"  # LOW | MEDIUM | HIGH
    requires_approval: bool = False


class ToolValidationError(Exception):
    """Raised when tool input or output fails schema validation."""

    def __init__(self, tool_name: str, direction: str, details: str):
        self.tool_name = tool_name
        self.direction = direction  # "input" or "output"
        self.details = details
        super().__init__(f"[{tool_name}] {direction} validation failed: {details}")


class ToolNotFoundError(Exception):
    """Raised when an unregistered tool is invoked."""
    pass


class ToolRegistry:
    """
    Central registry for all agent tools.

    Usage:
        registry = ToolRegistry()
        registry.register(ToolDefinition(...))
        result = registry.execute("lookup_catalog", {"item_name": "figma"})
    """

    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, tool_def: ToolDefinition) -> None:
        """Register a tool. Overwrites if a tool with the same name exists."""
        logger.info("Registering tool: %s (risk=%s)", tool_def.name, tool_def.risk_level)
        self._tools[tool_def.name] = tool_def

    def get(self, name: str) -> ToolDefinition:
        """Look up a tool by name."""
        if name not in self._tools:
            raise ToolNotFoundError(f"Tool '{name}' is not registered.")
        return self._tools[name]

    def list_tools(self) -> list[str]:
        """Return all registered tool names."""
        return list(self._tools.keys())

    def validate_input(self, name: str, params: dict[str, Any]) -> BaseModel:
        """
        Validate raw parameters against the tool's declared input schema.

        Returns the validated Pydantic model instance.
        Raises ToolValidationError on failure.
        """
        tool_def = self.get(name)
        try:
            return tool_def.input_schema(**params)
        except ValidationError as exc:
            raise ToolValidationError(name, "input", str(exc)) from exc

    def execute(self, name: str, params: dict[str, Any]) -> dict:
        """
        Validate input → call the tool function → validate output.

        Returns the validated output as a plain dict.
        """
        tool_def = self.get(name)

        # 1. Validate input
        validated_input = self.validate_input(name, params)
        logger.info("Tool [%s] input validated: %s", name, validated_input.model_dump())

        # 2. Execute the tool function
        raw_output = tool_def.function(**validated_input.model_dump())

        # 3. Validate output
        try:
            validated_output = tool_def.output_schema(**raw_output)
        except ValidationError as exc:
            raise ToolValidationError(name, "output", str(exc)) from exc

        logger.info("Tool [%s] executed successfully.", name)
        return validated_output.model_dump()
