# Architecture — Procurement Approval Agent

## Overview

This document describes the architecture of the Procurement Approval Agent, a lightweight enterprise backend that receives natural-language procurement requests, reasons about them through a tool pipeline, and returns structured decisions.

The system is designed around four key principles:

1. **Clear Runtime / Harness Boundary** — business logic lives in the Agent Harness, not in API handlers
2. **Verifiable Tool-calling Flow** — every tool call is validated, recorded, and auditable
3. **Explicit Approval / Guardrail Design** — high-risk operations are intercepted before execution
4. **Maintainable, Extensible Engineering** — each component has a single responsibility and can be swapped independently

---

## System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         API Layer                                │
│  POST /agent/run          POST /agent/runs/:id/approve          │
│  (thin handler — delegates everything to the harness)           │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Agent Harness                               │
│  (app/harness/agent_harness.py)                                 │
│                                                                  │
│  1. Init RunState           5. Approval Boundary Check          │
│  2. Prompt Injection Guard  6. Execute Tools                    │
│  3. Call Planner            7. Record Trace                     │
│  4. Validate Plan Output    8. Build & Validate Response        │
│                                                                  │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │   Planner    │  │  Guardrails  │  │   Tool Registry      │  │
│  │  (swappable) │  │              │  │                      │  │
│  │  ┌─────────┐ │  │ ┌──────────┐ │  │ ┌──────────────────┐ │  │
│  │  │  Rule   │ │  │ │ Prompt   │ │  │ │ lookup_catalog   │ │  │
│  │  │  Based  │ │  │ │ Injection│ │  │ │ check_policy     │ │  │
│  │  └─────────┘ │  │ └──────────┘ │  │ │ create_draft_po  │ │  │
│  │  ┌─────────┐ │  │ ┌──────────┐ │  │ │ submit_to_erp    │ │  │
│  │  │  LLM    │ │  │ │ Approval │ │  │ └──────────────────┘ │  │
│  │  │ (stub)  │ │  │ │ Boundary │ │  │                      │  │
│  │  └─────────┘ │  │ └──────────┘ │  │ Validates I/O with   │  │
│  └──────────────┘  └──────────────┘  │ Pydantic schemas     │  │
│                                       └──────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Schema Validation                            │
│  (app/schemas/ — Pydantic v2)                                   │
│                                                                  │
│  • AgentRunRequest     — incoming request validation            │
│  • AgentRunResponse    — final output schema enforcement        │
│  • Tool I/O schemas    — per-tool input & output validation     │
└─────────────────────────────────────────────────────────────────┘
```

---

## Agent Loop

The harness orchestrates each run through a deterministic pipeline:

```
Request → Injection Guard → Planner → [Missing Info?] → lookup_catalog
                                                            │
                                              ┌─────────────┘
                                              ▼
                                        check_policy
                                              │
                                   ┌──────────┴──────────┐
                                   │  Approval Boundary   │
                                   └──────────┬──────────┘
                                              │
                              ┌───────────────┼───────────────┐
                              ▼               ▼               ▼
                        create_draft_po  NEED_APPROVAL    REJECT
                              │
                              ▼
                      Final Response
```

### Step-by-step

1. **Prompt Injection Guard** — pattern-based scan for policy bypass / injection attempts. If detected, the run is immediately `REJECTED` with `CRITICAL` risk level.

2. **Planner** — parses the natural-language message to extract intent (item name, quantity, budget). If critical fields are missing, returns `ASK_CLARIFICATION`.

3. **lookup_catalog** — searches `fixtures/catalog.json` by name/alias. If the item isn't found, returns `ASK_CLARIFICATION`.

4. **check_policy** — evaluates the request against `fixtures/policies.json` (amount threshold, restricted categories) and `fixtures/budgets.json` (department budget).

5. **Approval Boundary** — a pre-execution gate that evaluates whether `create_draft_po` should be blocked. Checks: amount > $5,000, hardware category, enterprise_software category.

6. **create_draft_po** — only executed if the approval boundary allows it. Generates a unique PO with calculated totals.

7. **Response** — the run state is converted to a `AgentRunResponse` Pydantic model, which validates the schema before serialization.

---

## Tool Boundary

### Tool Registry (`app/tools/registry.py`)

The Tool Registry is the central registry for all agent tools. It enforces:

- **Registration** — each tool is registered with a name, function, Pydantic input schema, Pydantic output schema, and risk level.
- **Input Validation** — before executing a tool, the registry validates the input parameters against the tool's declared input schema. This prevents the planner/LLM from passing malformed or malicious parameters.
- **Output Validation** — after execution, the result is validated against the output schema.
- **Typed Errors** — validation failures raise `ToolValidationError` with tool name, direction (input/output), and details.

```python
# Registration
registry.register(ToolDefinition(
    name="lookup_catalog",
    function=lookup_catalog,
    input_schema=LookupCatalogInput,   # Pydantic model
    output_schema=LookupCatalogOutput, # Pydantic model
    risk_level="LOW",
))

# Execution — validates input, calls function, validates output
result = registry.execute("lookup_catalog", {"item_name": "figma"})
```

### Tool Risk Levels

| Tool | Risk Level | Requires Approval |
|------|-----------|-------------------|
| `lookup_catalog` | LOW | No |
| `check_policy` | LOW | No |
| `create_draft_po` | HIGH | Yes (conditional) |
| `submit_to_erp` | HIGH | Yes (always) |

---

## Approval Boundary

### How it works

The approval boundary (`app/guardrails/approval_boundary.py`) is a **pre-execution gate** that the harness evaluates before invoking any high-risk tool. It is separate from the policy check tool — `check_policy` evaluates business rules, while the approval boundary enforces execution safety.

### Conditions that trigger human approval

| Condition | Policy ID | Result |
|-----------|-----------|--------|
| Amount > $5,000 | policy_001 | `NEED_HUMAN_APPROVAL` |
| Hardware purchase | policy_002 | `NEED_HUMAN_APPROVAL` |
| Enterprise software | policy_003 | `NEED_HUMAN_APPROVAL` |
| Prompt injection detected | policy_004 | `REJECT` (CRITICAL) |

### Enforcement

When the approval boundary blocks a tool:
1. The tool call is recorded in the trace with `status: "blocked"`
2. The run enters `AWAITING_APPROVAL` status
3. The PO data is stashed for later use by the `/approve` endpoint
4. No state-mutating tool is executed

### Bonus: Approval Flow

```
POST /agent/runs/{run_id}/approve
```

When a human approves a pending run:
1. The harness retrieves the stashed PO data
2. Executes `create_draft_po` with the previously validated parameters
3. Returns the completed `AgentRunResponse` with the created PO

---

## Schema Validation

Schema validation is enforced at three levels:

### 1. Request Validation (API layer)

```python
class AgentRunRequest(BaseModel):
    user_id: str = Field(..., min_length=1)
    department: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1)
```

FastAPI automatically returns HTTP 422 for invalid requests.

### 2. Tool I/O Validation (Tool Registry)

Each tool declares its own input and output Pydantic models:

```python
class LookupCatalogInput(BaseModel):
    item_name: str = Field(..., min_length=1)

class CheckPolicyInput(BaseModel):
    item_category: str
    total_amount: float = Field(..., ge=0)
    department: str = Field(..., min_length=1)
    quantity: int = Field(..., gt=0)
```

The registry validates inputs **before** execution and outputs **after**.

### 3. Final Output Validation (Harness)

The final `AgentRunResponse` is a Pydantic model that validates itself on construction:

```python
class AgentRunResponse(BaseModel):
    run_id: str
    status: RunStatus          # Enum
    decision: Decision         # Nested model with action, risk_level, etc.
    draft_po: Optional[DraftPO]
    tool_calls: list[ToolCallRecord]
```

Any schema violation raises a `ValidationError` before the response reaches the client.

---

## Planner Architecture

### Interface

```python
class BasePlanner(ABC):
    @abstractmethod
    def plan(self, message: str, department: str) -> PlannerOutput:
        ...
```

### Implementations

| Planner | Config | Description |
|---------|--------|-------------|
| `RuleBasedPlanner` | `PLANNER_MODE="rule_based"` | Regex-based extraction for both English and Chinese |
| `LLMPlanner` | `PLANNER_MODE="llm"` | Stub for OpenAI/Anthropic API integration |

The harness depends only on `BasePlanner`, so swapping planners requires changing one config value — no orchestration logic changes.

---

## Directory Structure

```
app/
├── main.py                    # FastAPI entry point
├── config.py                  # Settings + fixture loaders
├── api/routes.py              # Thin HTTP handlers
├── harness/
│   ├── agent_harness.py       # Core orchestrator
│   └── run_state.py           # Mutable run state container
├── planner/
│   ├── base.py                # Abstract planner interface
│   ├── rule_based_planner.py  # Default: regex-based parsing
│   └── llm_planner.py         # Stub: LLM-backed planning
├── tools/
│   ├── registry.py            # Tool registration + validation
│   └── implementations/
│       ├── lookup_catalog.py
│       ├── check_policy.py
│       ├── create_draft_po.py
│       └── submit_to_erp.py
├── guardrails/
│   ├── prompt_injection.py    # Pattern-based injection detection
│   └── approval_boundary.py   # Pre-execution approval gate
└── schemas/
    ├── request.py             # AgentRunRequest
    ├── response.py            # AgentRunResponse + sub-models
    └── tool_schemas.py        # Per-tool I/O schemas
```
