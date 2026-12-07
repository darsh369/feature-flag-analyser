from typing import List, Dict
from pydantic import BaseModel, Field


# ── Step 1 output: what the LLM extracts from the raw document ──────────────
class ExtractedContext(BaseModel):
    feature_name: str = Field(description="Name of the feature flag.")
    intent: str = Field(description="Primary purpose of the feature flag.")
    components: List[str] = Field(description="Explicit components or services mentioned.")
    dependencies: List[str] = Field(description="Dependencies such as DB migrations, APIs, or services.")


# ── Step 2 output: affected areas as a proper list, not a split string ───────
class AffectedAreas(BaseModel):
    areas: List[str] = Field(description="All systems, services, UI flows, or processes affected.")


# ── Step 3 output: FLAG ON vs FLAG OFF behaviour ─────────────────────────────
class ScenarioAnalysis(BaseModel):
    flag_on: List[str] = Field(description="Behavioural changes when the flag is enabled.")
    flag_off: List[str] = Field(description="Behavioural changes when the flag is disabled.")


# ── Step 4 output: risks as a proper list, not a split string ────────────────
class RiskList(BaseModel):
    risks: List[str] = Field(description="Potential technical or operational risks.")


# ── Final report returned by the API ─────────────────────────────────────────
class ImpactReport(BaseModel):
    intent: str
    affected_areas: List[str]
    scenarios: Dict[str, List[str]]
    risks: List[str]
    rollout_plan: str
