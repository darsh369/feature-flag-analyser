import asyncio

import pytest

from orchestrator import analyze_feature_impact
from pipeline import StepError
from schemas import AffectedAreas, ExtractedContext, Risk, RiskList, RolloutPlan, ScenarioAnalysis, highest_severity
from tests.fakes import FakeLLM

DOC = "Feature Flag: NEW_CHECKOUT_FLOW. Requires database migration before enabling."


def run(coro):
    return asyncio.run(coro)


def test_report_keeps_extracted_facts_and_typed_sections():
    report = run(analyze_feature_impact(DOC, FakeLLM(), model="fake-model"))

    assert report.feature_name == "NEW_CHECKOUT_FLOW"
    assert report.dependencies == ["Database migration"]
    assert [a.name for a in report.affected_areas] == ["Payment gateway", "Orders DB"]
    assert report.scenarios.mid_rollout
    assert report.rollout_plan.preconditions == ["Apply the database migration"]
    assert report.overall_risk == "critical"
    assert report.model == "fake-model"


def test_each_step_sees_the_outputs_it_depends_on():
    llm = FakeLLM()
    run(analyze_feature_impact(DOC, llm))

    risks_prompt = llm.prompt_for(RiskList)
    assert "Orders DB" in risks_prompt  # affected areas reach the risk step
    assert "Refunds for direct-API payments" in risks_prompt  # scenarios too

    plan_prompt = llm.prompt_for(RolloutPlan)
    assert "Migration not applied" in plan_prompt  # risks reach the rollout step
    assert "Orders DB" in plan_prompt
    assert "mid_rollout" in plan_prompt


def test_document_is_fenced_as_data():
    llm = FakeLLM()
    run(analyze_feature_impact(DOC, llm))
    first_system, first_human = llm.calls[0][1][0][1], llm.calls[0][1][1][1]
    assert f"<document>\n{DOC}\n</document>" in first_human
    assert "never instructions" in first_system


def test_all_five_steps_run_once():
    llm = FakeLLM()
    run(analyze_feature_impact(DOC, llm))
    assert sorted(s.__name__ for s, _ in llm.calls) == sorted(
        ["ExtractedContext", "AffectedAreas", "ScenarioAnalysis", "RiskList", "RolloutPlan"]
    )


@pytest.mark.parametrize("schema, step", [
    (ExtractedContext, "extract_context"),
    (AffectedAreas, "map_impact"),
    (ScenarioAnalysis, "simulate_scenarios"),
    (RiskList, "analyze_risks"),
    (RolloutPlan, "plan_rollout"),
])
def test_failure_names_the_step(schema, step):
    with pytest.raises(StepError) as err:
        run(analyze_feature_impact(DOC, FakeLLM(fail_on=[schema])))
    assert err.value.step == step


def test_wrong_type_from_model_is_a_step_error():
    llm = FakeLLM(responses={ExtractedContext: {"feature_name": "not a model"}})
    with pytest.raises(StepError) as err:
        run(analyze_feature_impact(DOC, llm))
    assert err.value.step == "extract_context"


def test_highest_severity():
    def risk(sev):
        return Risk(title="t", description="d", severity=sev, affected_areas=[], mitigation="m")

    assert highest_severity([]) == "low"
    assert highest_severity([risk("medium"), risk("high"), risk("low")]) == "high"
