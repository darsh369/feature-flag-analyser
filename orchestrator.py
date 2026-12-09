"""
orchestrator.py

Builds the LLM from environment variables and runs the pipeline. It knows nothing about HTTP:
errors are raised as ConfigError / StepError and main.py turns them into responses.
"""

import asyncio
import logging
import os
import time
from typing import Any

from pipeline import (
    analyze_risks,
    extract_context,
    map_impact,
    plan_rollout,
    simulate_scenarios,
)
from schemas import ImpactReport, highest_severity

log = logging.getLogger("analyser")

DEFAULT_MODEL = "gpt-4o"


class ConfigError(Exception):
    """The server is missing configuration (e.g. OPENAI_API_KEY)."""


def model_name() -> str:
    return os.getenv("OPENAI_MODEL", DEFAULT_MODEL)


def build_llm() -> Any:
    """Creates the chat model. Imported lazily so tests and tooling don't need langchain-openai."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ConfigError("OPENAI_API_KEY is not set")

    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=model_name(),
        temperature=0,
        api_key=api_key,
        timeout=float(os.getenv("LLM_TIMEOUT_SECONDS", "60")),
        max_retries=int(os.getenv("LLM_MAX_RETRIES", "2")),
    )


async def analyze_feature_impact(document: str, llm: Any, model: str = DEFAULT_MODEL) -> ImpactReport:
    started = time.perf_counter()

    context = await extract_context(document, llm)
    log.info("extract_context done: flag=%s", context.feature_name)

    # Steps 2 and 3 depend only on step 1, so they run at the same time.
    areas, scenarios = await asyncio.gather(map_impact(context, llm), simulate_scenarios(context, llm))
    log.info("map_impact + simulate_scenarios done: %d areas", len(areas.areas))

    risks = await analyze_risks(context, areas, scenarios, llm)
    log.info("analyze_risks done: %d risks", len(risks.risks))

    plan = await plan_rollout(context, areas, scenarios, risks, llm)
    elapsed = round(time.perf_counter() - started, 2)
    log.info("plan_rollout done: strategy=%s, total %.2fs", plan.strategy, elapsed)

    return ImpactReport(
        feature_name=context.feature_name,
        intent=context.intent,
        components=context.components,
        dependencies=context.dependencies,
        affected_areas=areas.areas,
        scenarios=scenarios,
        risks=risks.risks,
        overall_risk=highest_severity(risks.risks),
        rollout_plan=plan,
        model=model,
        elapsed_seconds=elapsed,
    )
