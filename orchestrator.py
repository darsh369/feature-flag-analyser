"""
orchestrator.py

Runs the 5-step pipeline in sequence.
Each step's output feeds into the next — this is what makes it "agentic".

The LLM is created here (not globally) so the API key is read fresh
per-request and the model/provider can be configured via environment variables.
"""

import os
from langchain_openai import ChatOpenAI
from fastapi import HTTPException

from schemas import ImpactReport
from pipeline import (
    extract_context,
    map_impact,
    simulate_scenarios,
    analyze_risks,
    generate_report,
)


async def analyze_feature_impact(docs_text: str) -> ImpactReport:
    """
    Runs the full agentic pipeline and returns a structured ImpactReport.

    Steps:
      1. extract_context    — parse the raw document into structured facts
      2. map_impact         — identify all affected system areas
      3. simulate_scenarios — reason FLAG ON vs FLAG OFF
      4. analyze_risks      — identify what could go wrong
      5. generate_report    — produce rollout plan and final report
    """

    # LLM is created here, not at module level.
    # This means the API key is read at call time (not startup),
    # and you can easily swap model or temperature per environment.
    llm = ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-4o"),
        temperature=0,
        api_key=os.getenv("OPENAI_API_KEY"),
    )

    try:
        # Step 1 — understand what the flag does
        context = await extract_context(docs_text, llm)

        # Step 2 — find all affected areas (structured list, not a raw string)
        affected_areas = await map_impact(context, llm)

        # Step 3 — simulate FLAG ON and FLAG OFF behaviour
        scenarios = await simulate_scenarios(context, llm)

        # Step 4 — identify risks (structured list, not a raw string)
        risks = await analyze_risks(context, scenarios, llm)

        # Step 5 — assemble the final report with rollout plan
        report = await generate_report(context, affected_areas, scenarios, risks, llm)

        return report

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")
