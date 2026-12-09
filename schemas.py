"""
schemas.py

Every step of the pipeline returns one of these Pydantic models, and the API returns ImpactReport.
The LLM fills them through OpenAI's structured output, so the field descriptions double as instructions.
"""

from typing import List, Literal

from pydantic import BaseModel, Field, field_validator

MAX_DOCUMENT_CHARS = 20_000

Severity = Literal["low", "medium", "high", "critical"]
SEVERITY_ORDER = {"low": 0, "medium": 1, "high": 2, "critical": 3}


# ── API request ──────────────────────────────────────────────────────────────
class AnalysisRequest(BaseModel):
    document_content: str = Field(
        min_length=20,
        max_length=MAX_DOCUMENT_CHARS,
        description="Feature flag documentation: flag spec, design notes, ADRs, runbooks.",
    )

    @field_validator("document_content")
    @classmethod
    def not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < 20:
            raise ValueError("document_content must contain at least 20 non-blank characters")
        return stripped

    model_config = {
        "json_schema_extra": {
            "example": {
                "document_content": (
                    "Feature Flag: NEW_CHECKOUT_FLOW. "
                    "Intent: Replace the legacy Stripe integration with a direct API. "
                    "Affects: Payment gateway and User Profile page. "
                    "Notes: Requires database migration before enabling."
                )
            }
        }
    }


# ── Step 1: facts pulled from the document ───────────────────────────────────
class ExtractedContext(BaseModel):
    feature_name: str = Field(description="Name of the feature flag, exactly as written in the document.")
    intent: str = Field(description="One or two sentences on what the flag is for.")
    components: List[str] = Field(description="Components, services or pages the document explicitly mentions.")
    dependencies: List[str] = Field(
        description="Things that must exist or happen first: DB migrations, other flags, APIs, config, vendors."
    )


# ── Step 2: everything the flag touches ──────────────────────────────────────
class AffectedArea(BaseModel):
    name: str = Field(description="Short name of the system, service, UI flow or process.")
    category: Literal["frontend", "backend", "api", "integration", "data", "operations"]
    reason: str = Field(description="Why this area is affected by the flag.")


class AffectedAreas(BaseModel):
    areas: List[AffectedArea]


# ── Step 3: behaviour in each state ──────────────────────────────────────────
class ScenarioAnalysis(BaseModel):
    flag_on: List[str] = Field(description="What changes for users and systems when the flag is enabled.")
    flag_off: List[str] = Field(description="What happens when the flag is disabled, including after it was on.")
    mid_rollout: List[str] = Field(
        description="What happens while some users or instances have the flag on and others off."
    )


# ── Step 4: what could go wrong ──────────────────────────────────────────────
class Risk(BaseModel):
    title: str = Field(description="Short name for the risk.")
    description: str = Field(description="What could go wrong and how it would show up.")
    severity: Severity
    affected_areas: List[str] = Field(description="Names of affected areas (from the impact map) this risk touches.")
    mitigation: str = Field(description="Concrete step that reduces or detects this risk.")


class RiskList(BaseModel):
    risks: List[Risk]


# ── Step 5: how to ship it safely ────────────────────────────────────────────
class RolloutStage(BaseModel):
    name: str = Field(description="e.g. 'Internal users', 'Canary 5%', '50%', '100%'.")
    audience: str = Field(description="Who gets the flag in this stage.")
    exit_criteria: str = Field(description="Measurable condition to move to the next stage.")


class RolloutPlan(BaseModel):
    strategy: Literal["canary", "percentage", "staged", "full"]
    preconditions: List[str] = Field(description="Must be done before the first stage, e.g. run the migration.")
    stages: List[RolloutStage]
    monitoring: List[str] = Field(description="Metrics, dashboards and alerts to watch during the rollout.")
    rollback_triggers: List[str] = Field(description="Signals that mean the flag should be turned off.")
    rollback_steps: List[str] = Field(description="Ordered steps to roll back safely, including data clean-up.")


# ── Final report ─────────────────────────────────────────────────────────────
class ImpactReport(BaseModel):
    feature_name: str
    intent: str
    components: List[str]
    dependencies: List[str]
    affected_areas: List[AffectedArea]
    scenarios: ScenarioAnalysis
    risks: List[Risk]
    overall_risk: Severity = Field(description="Highest severity among the risks ('low' if there are none).")
    rollout_plan: RolloutPlan
    model: str = Field(description="LLM model that produced the report.")
    elapsed_seconds: float


def highest_severity(risks: List[Risk]) -> Severity:
    if not risks:
        return "low"
    return max((r.severity for r in risks), key=SEVERITY_ORDER.__getitem__)
