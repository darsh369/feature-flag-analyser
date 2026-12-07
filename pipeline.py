"""
pipeline.py

Each function is one reasoning step in the agentic workflow.
All functions are async and use chain.ainvoke() so FastAPI's
event loop is never blocked.

Flow:
  extract_context()    →  understand what the flag does
  map_impact()         →  find all affected system areas
  simulate_scenarios() →  reason FLAG ON vs FLAG OFF
  analyze_risks()      →  identify what could go wrong
  generate_report()    →  produce the final rollout plan
"""

from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from langchain.output_parsers import PydanticOutputParser

from schemas import (
    ExtractedContext,
    AffectedAreas,
    ScenarioAnalysis,
    RiskList,
    ImpactReport,
)


# ── Step 1: Extract Context ───────────────────────────────────────────────────
# Reads the raw document and pulls out structured facts about the flag.
async def extract_context(docs_text: str, llm: ChatOpenAI) -> ExtractedContext:
    parser = PydanticOutputParser(pydantic_object=ExtractedContext)

    prompt = ChatPromptTemplate.from_template(
        """You are a senior backend engineer.

Extract structured information from the feature flag documentation.

{format_instructions}

Focus on:
- Feature name
- Intent
- Explicit components mentioned
- Dependencies (like DB migrations, services, APIs)

CONTEXT:
{context}
"""
    )

    chain = prompt | llm | parser

    # ainvoke() is the async version of invoke() — required for FastAPI
    return await chain.ainvoke({
        "context": docs_text,
        "format_instructions": parser.get_format_instructions()
    })


# ── Step 2: Map Impact ────────────────────────────────────────────────────────
# Goes beyond the explicit doc — reasons about what ELSE could be affected.
# Uses PydanticOutputParser so we get a clean List[str], not a split string.
async def map_impact(context: ExtractedContext, llm: ChatOpenAI) -> AffectedAreas:
    parser = PydanticOutputParser(pydantic_object=AffectedAreas)

    prompt = ChatPromptTemplate.from_template(
        """You are a system architect.

Given the feature flag context, identify ALL affected areas.

Think beyond explicitly mentioned components:
- Frontend flows
- Backend services
- APIs and integrations
- Operational processes
- Data pipelines or storage

{format_instructions}

Context:
{context}
"""
    )

    chain = prompt | llm | parser

    return await chain.ainvoke({
        "context": context.model_dump(),
        "format_instructions": parser.get_format_instructions()
    })


# ── Step 3: Simulate Scenarios ────────────────────────────────────────────────
# Reasons through what the system looks like with the flag ON vs OFF.
async def simulate_scenarios(context: ExtractedContext, llm: ChatOpenAI) -> ScenarioAnalysis:
    parser = PydanticOutputParser(pydantic_object=ScenarioAnalysis)

    prompt = ChatPromptTemplate.from_template(
        """You are a senior engineer performing rollout analysis.

Simulate behaviour in TWO scenarios:

1. Feature flag ENABLED
2. Feature flag DISABLED

Think step-by-step:
- What changes in each scenario?
- What breaks or gets bypassed?
- What new code paths are activated?

{format_instructions}

Context:
{context}
"""
    )

    chain = prompt | llm | parser

    return await chain.ainvoke({
        "context": context.model_dump(),
        "format_instructions": parser.get_format_instructions()
    })


# ── Step 4: Analyze Risks ─────────────────────────────────────────────────────
# Takes context + scenarios and identifies what could go wrong.
# Uses PydanticOutputParser so we get a clean List[str], not a split string.
async def analyze_risks(
    context: ExtractedContext,
    scenarios: ScenarioAnalysis,
    llm: ChatOpenAI
) -> RiskList:
    parser = PydanticOutputParser(pydantic_object=RiskList)

    prompt = ChatPromptTemplate.from_template(
        """You are a production reliability expert.

Identify risks considering:
- Partial rollout edge cases
- Missing or incomplete dependencies
- Backward compatibility issues
- Data consistency during transition
- Integration failures with downstream services

{format_instructions}

Context:
{context}

Scenarios:
{scenarios}
"""
    )

    chain = prompt | llm | parser

    return await chain.ainvoke({
        "context": context.model_dump(),
        "scenarios": scenarios.model_dump(),
        "format_instructions": parser.get_format_instructions()
    })


# ── Step 5: Generate Final Report ─────────────────────────────────────────────
# Assembles everything into the final ImpactReport with a rollout plan.
async def generate_report(
    context: ExtractedContext,
    affected_areas: AffectedAreas,
    scenarios: ScenarioAnalysis,
    risks: RiskList,
    llm: ChatOpenAI,
) -> ImpactReport:

    prompt = ChatPromptTemplate.from_template(
        """You are a Staff Engineer summarizing rollout readiness.

Generate a concise rollout plan covering:
- Recommended strategy (canary, percentage-based, or full rollout)
- Monitoring and alerting approach during rollout
- Rollback approach if issues arise

Context:
{context}

Risks:
{risks}
"""
    )

    chain = prompt | llm

    rollout_plan = (await chain.ainvoke({
        "context": context.model_dump(),
        "risks": risks.risks
    })).content

    return ImpactReport(
        intent=context.intent,
        affected_areas=affected_areas.areas,       # .areas from AffectedAreas model
        scenarios={
            "flag_on":  scenarios.flag_on,
            "flag_off": scenarios.flag_off,
        },
        risks=risks.risks,                         # .risks from RiskList model
        rollout_plan=rollout_plan,
    )
