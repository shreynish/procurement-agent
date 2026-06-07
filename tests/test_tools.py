"""
Unit tests for the Tool Registry and tool implementations.
"""

import pytest

from app.tools.registry import (
    ToolDefinition,
    ToolNotFoundError,
    ToolRegistry,
    ToolValidationError,
)
from app.schemas.tool_schemas import (
    LookupCatalogInput,
    LookupCatalogOutput,
    CheckPolicyInput,
    CheckPolicyOutput,
    CreateDraftPOInput,
    CreateDraftPOOutput,
)
from app.tools.implementations.lookup_catalog import lookup_catalog
from app.tools.implementations.check_policy import check_policy
from app.tools.implementations.create_draft_po import create_draft_po


# ─── ToolRegistry Tests ────────────────────────────────────────────────────────

class TestToolRegistry:
    """Tests for the ToolRegistry class."""

    def setup_method(self):
        self.registry = ToolRegistry()
        self.registry.register(ToolDefinition(
            name="lookup_catalog",
            description="Search catalog",
            function=lookup_catalog,
            input_schema=LookupCatalogInput,
            output_schema=LookupCatalogOutput,
        ))

    def test_register_and_get(self):
        tool = self.registry.get("lookup_catalog")
        assert tool.name == "lookup_catalog"

    def test_get_nonexistent_tool_raises(self):
        with pytest.raises(ToolNotFoundError):
            self.registry.get("nonexistent_tool")

    def test_list_tools(self):
        assert "lookup_catalog" in self.registry.list_tools()

    def test_input_validation_success(self):
        result = self.registry.validate_input("lookup_catalog", {"item_name": "figma"})
        assert result.item_name == "figma"

    def test_input_validation_failure(self):
        with pytest.raises(ToolValidationError) as exc_info:
            self.registry.validate_input("lookup_catalog", {"item_name": ""})
        assert "input" in exc_info.value.direction

    def test_input_validation_missing_field(self):
        with pytest.raises(ToolValidationError):
            self.registry.validate_input("lookup_catalog", {})

    def test_execute_success(self):
        result = self.registry.execute("lookup_catalog", {"item_name": "figma"})
        assert result["found"] is True
        assert result["item"]["name"] == "Figma Enterprise Seat"


# ─── lookup_catalog Tests ──────────────────────────────────────────────────────

class TestLookupCatalog:
    """Tests for the lookup_catalog tool."""

    def test_exact_name_match(self):
        result = lookup_catalog(item_name="Figma Enterprise Seat")
        assert result["found"] is True
        assert result["item"]["id"] == "item_figma_enterprise"

    def test_alias_match(self):
        result = lookup_catalog(item_name="macbook")
        assert result["found"] is True
        assert result["item"]["id"] == "item_macbook_pro"

    def test_case_insensitive(self):
        result = lookup_catalog(item_name="FIGMA")
        assert result["found"] is True

    def test_not_found(self):
        result = lookup_catalog(item_name="nonexistent_item_xyz")
        assert result["found"] is False
        assert result["item"] is None

    def test_partial_match(self):
        result = lookup_catalog(item_name="oracle")
        assert result["found"] is True
        assert result["item"]["id"] == "item_oracle_license"


# ─── check_policy Tests ───────────────────────────────────────────────────────

class TestCheckPolicy:
    """Tests for the check_policy tool."""

    def test_low_risk_software_pass(self):
        result = check_policy(
            item_category="software",
            total_amount=2400,
            department="marketing",
            quantity=3,
        )
        assert result["approved"] is True
        assert result["requires_human_approval"] is False
        assert len(result["violations"]) == 0

    def test_amount_exceeds_threshold(self):
        result = check_policy(
            item_category="software",
            total_amount=8000,
            department="marketing",
            quantity=10,
        )
        assert result["approved"] is False
        assert result["requires_human_approval"] is True
        assert any(v["policy_id"] == "policy_001" for v in result["violations"])

    def test_hardware_restricted(self):
        result = check_policy(
            item_category="hardware",
            total_amount=2500,
            department="engineering",
            quantity=1,
        )
        assert result["requires_human_approval"] is True
        assert any(v["policy_id"] == "policy_002" for v in result["violations"])

    def test_enterprise_software_restricted(self):
        result = check_policy(
            item_category="enterprise_software",
            total_amount=12000,
            department="engineering",
            quantity=1,
        )
        assert result["requires_human_approval"] is True

    def test_budget_insufficient(self):
        result = check_policy(
            item_category="software",
            total_amount=4000,
            department="finance",
            quantity=5,
        )
        assert result["budget_sufficient"] is False


# ─── create_draft_po Tests ─────────────────────────────────────────────────────

class TestCreateDraftPO:
    """Tests for the create_draft_po tool."""

    def test_creates_po_with_correct_total(self):
        result = create_draft_po(
            item_id="item_figma_enterprise",
            item_name="Figma Enterprise Seat",
            quantity=3,
            unit_price=800,
            department="marketing",
        )
        assert result["quantity"] == 3
        assert result["estimated_total"] == 2400
        assert result["status"] == "DRAFT"
        assert result["po_id"].startswith("PO-")

    def test_po_id_is_unique(self):
        r1 = create_draft_po(
            item_id="item_figma_enterprise",
            item_name="Figma Enterprise Seat",
            quantity=1, unit_price=800, department="marketing",
        )
        r2 = create_draft_po(
            item_id="item_figma_enterprise",
            item_name="Figma Enterprise Seat",
            quantity=1, unit_price=800, department="marketing",
        )
        assert r1["po_id"] != r2["po_id"]
