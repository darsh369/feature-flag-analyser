# Feature Flag Impact Analyser

An agentic AI pipeline that analyses feature flag documentation and produces a structured impact report *before* a flag is enabled or disabled: affected system areas, ON/OFF behaviour, risks, and a rollout/rollback plan.

Built with **Python, FastAPI, LangChain, GPT-4o and Pydantic**.

## Why

Feature flags look simple but are operationally risky. Teams rarely have a clear picture of which services, UI flows or integrations a toggle touches, nobody reasons through the flag-OFF / mid-rollout case, and rollback plans are written after the incident. This tool turns flag docs, architecture notes and decision records into a reviewable impact report.

## How it works

Five sequential LLM calls. Each step returns a typed Pydantic object that feeds the next step.

```
document
   -> extract_context()     ExtractedContext   (name, intent, components, dependencies)
   -> map_impact()          AffectedAreas      (frontend, backend, APIs, integrations, ops)
   -> simulate_scenarios()  ScenarioAnalysis   (flag ON vs flag OFF)
   -> analyze_risks()       RiskList           (partial rollout, deps, compat, data consistency)
   -> generate_report()     ImpactReport       (+ rollout and rollback plan)
```

Each step is `prompt | llm | PydanticOutputParser`, called with `ainvoke()` so the FastAPI event loop is never blocked.

## Project structure

| File | Responsibility |
|---|---|
| `schemas.py` | All Pydantic models (step inputs/outputs and the final report) |
| `pipeline.py` | The five async reasoning steps |
| `orchestrator.py` | Creates the LLM per request and runs steps 1 to 5 in order |
| `main.py` | FastAPI app: `POST /analyze-flag`, `GET /health` |

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # add your OPENAI_API_KEY
uvicorn main:app --reload
```

Interactive docs: http://localhost:8000/docs

```bash
curl -X POST http://localhost:8000/analyze-flag \
  -H "Content-Type: application/json" \
  -d '{"document_content": "Feature Flag: NEW_CHECKOUT_FLOW. Intent: Replace the legacy Stripe integration with a direct API. Affects: Payment gateway and User Profile page. Notes: Requires database migration before enabling."}'
```

Response shape:

```json
{
  "intent": "...",
  "affected_areas": ["..."],
  "scenarios": { "flag_on": ["..."], "flag_off": ["..."] },
  "risks": ["..."],
  "rollout_plan": "..."
}
```

## Design tradeoff: 5 calls vs 1

| | 5 calls (current) | 1 big prompt |
|---|---|---|
| Latency | roughly 20 to 40 s | roughly 8 to 12 s |
| Reasoning quality | Higher, each step is focused | Shallower, single pass |
| Token cost | about 5x | 1x |

Chosen because this is internal pre-rollout tooling where correctness matters more than latency.

## Status: project-ready, not production-ready

Works end to end and is cleanly structured, but still missing:

- [ ] API key auth on the endpoint
- [ ] Rate limiting (e.g. `slowapi`)
- [ ] LLM timeout and retries (`request_timeout`, `max_retries`)
- [ ] Per-step error handling (which step failed)
- [ ] Input length validation
- [ ] Structured logging
- [ ] Dockerfile
- [ ] Unit tests with a mocked LLM
- [ ] Multi-provider support (swap `ChatOpenAI` for `ChatAnthropic` / Gemini)

## License

Add a LICENSE of your choice (MIT is a common default).
