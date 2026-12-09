"""A stand-in for a LangChain chat model, so tests run without an API key or network."""

from schemas import (
    AffectedArea,
    AffectedAreas,
    ExtractedContext,
    Risk,
    RiskList,
    RolloutPlan,
    RolloutStage,
    ScenarioAnalysis,
)

CANNED = {
    ExtractedContext: ExtractedContext(
        feature_name="NEW_CHECKOUT_FLOW",
        intent="Replace the legacy Stripe integration with a direct API.",
        components=["Payment gateway", "User Profile page"],
        dependencies=["Database migration"],
    ),
    AffectedAreas: AffectedAreas(areas=[
        AffectedArea(name="Payment gateway", category="integration", reason="Provider is swapped."),
        AffectedArea(name="Orders DB", category="data", reason="New payment columns."),
    ]),
    ScenarioAnalysis: ScenarioAnalysis(
        flag_on=["Payments go through the direct API"],
        flag_off=["Payments go through Stripe"],
        mid_rollout=["Refunds for direct-API payments requested by a Stripe-path user may fail"],
    ),
    RiskList: RiskList(risks=[
        Risk(title="Migration not applied", description="New code reads missing columns.", severity="critical",
             affected_areas=["Orders DB"], mitigation="Run the migration as a precondition."),
        Risk(title="Refund mismatch", description="Mixed providers mid-rollout.", severity="medium",
             affected_areas=["Payment gateway"], mitigation="Route refunds by original provider."),
    ]),
    RolloutPlan: RolloutPlan(
        strategy="canary",
        preconditions=["Apply the database migration"],
        stages=[RolloutStage(name="Canary 5%", audience="5% of users", exit_criteria="Error rate < 0.1% for 24h")],
        monitoring=["Payment success rate"],
        rollback_triggers=["Payment success rate drops by 2%"],
        rollback_steps=["Turn the flag off", "Reconcile direct-API payments"],
    ),
}


class FakeRunnable:
    def __init__(self, llm, schema):
        self.llm, self.schema = llm, schema

    async def ainvoke(self, messages):
        self.llm.calls.append((self.schema, messages))
        if self.schema in self.llm.fail_on:
            raise RuntimeError("upstream exploded: secret-internal-detail")
        return self.llm.responses[self.schema]


class FakeLLM:
    def __init__(self, fail_on=(), responses=None):
        self.calls = []
        self.fail_on = set(fail_on)
        self.responses = {**CANNED, **(responses or {})}

    def with_structured_output(self, schema):
        return FakeRunnable(self, schema)

    def prompt_for(self, schema) -> str:
        """The human message sent for a given step."""
        for called_schema, messages in self.calls:
            if called_schema is schema:
                return messages[-1][1]
        raise AssertionError(f"{schema.__name__} was never requested")
