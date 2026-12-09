# Feature Flag Analyser

A multi-step LLM pipeline that reads feature flag documentation and produces a structured impact report
*before* a flag is turned on or off. The report covers affected systems, ON / OFF / mid-rollout behaviour,
rated risks, and a staged rollout and rollback plan.

Built with **Python, FastAPI, LangChain, GPT-4o and Pydantic**.

## Why

Feature flags look simple but are operationally risky. Teams rarely have a clear picture of which services,
UI flows or integrations a toggle touches. Few people think through the mid-rollout state, where some users
have the flag and others don't. Rollback plans often get written after the incident. This tool turns flag
docs, architecture notes and decision records into a report you can review before shipping.

## How it works

Five LLM steps. Each returns a typed Pydantic model through the model's structured-output support
(`llm.with_structured_output(Model)`), so every step gives back a valid object instead of text that has to
be parsed. Later steps receive everything they depend on:

```mermaid
flowchart LR
    D[Document] --> C["1 · Extract context<br/>name, intent, components, dependencies"]
    C --> A["2 · Map impact<br/>affected areas by category"]
    C --> S["3 · Simulate scenarios<br/>flag ON / OFF / mid-rollout"]
    A --> R["4 · Analyse risks<br/>severity, affected areas, mitigation"]
    S --> R
    C --> R
    A --> P["5 · Plan rollout<br/>preconditions, stages, monitoring, rollback"]
    S --> P
    R --> P
    P --> I[ImpactReport]
```

- Steps 2 and 3 only need step 1, so they **run in parallel** (`asyncio.gather`). The pipeline makes four rounds of calls instead of five.
- The **risk step** sees the affected areas and the scenarios. The **rollout step** sees all of these plus the risks, so the plan addresses the actual risks found.
- The input document goes inside `<document>` tags, and the system prompt tells the model to treat it as data, not instructions. This is a basic defence against prompt injection.

## Project structure

| File | Responsibility |
|---|---|
| `schemas.py` | Pydantic models for the request, each step's output and the final report |
| `pipeline.py` | The five reasoning steps; each failure is raised as a `StepError` naming the step |
| `orchestrator.py` | Builds the LLM from environment variables and runs the steps; no HTTP code |
| `main.py` | FastAPI app: `POST /analyze-flag`, `GET /health`, error mapping, optional API key |
| `tests/` | Pytest suite with a fake LLM (no API key or network needed) |

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # add your OPENAI_API_KEY
uvicorn main:app --reload
```

Or with Docker:

```bash
docker build -t feature-flag-analyser .
docker run -p 8000:8000 --env-file .env feature-flag-analyser
```

Interactive docs are at http://localhost:8000/docs.

```bash
curl -X POST http://localhost:8000/analyze-flag \
  -H "Content-Type: application/json" \
  -d '{"document_content": "Feature Flag: NEW_CHECKOUT_FLOW. Intent: Replace the legacy Stripe integration with a direct API. Affects: Payment gateway and User Profile page. Notes: Requires database migration before enabling."}'
```

The response looks like this (values shortened):

```json
{
  "feature_name": "NEW_CHECKOUT_FLOW",
  "intent": "Replace the legacy Stripe integration with a direct payment API.",
  "components": ["Payment gateway", "User Profile page"],
  "dependencies": ["Database migration"],
  "affected_areas": [
    { "name": "Orders database", "category": "data", "reason": "New payment columns written by the direct API path." }
  ],
  "scenarios": {
    "flag_on": ["..."],
    "flag_off": ["..."],
    "mid_rollout": ["Refunds for direct-API payments requested through the Stripe path may fail"]
  },
  "risks": [
    {
      "title": "Migration not applied before enabling",
      "description": "...",
      "severity": "critical",
      "affected_areas": ["Orders database"],
      "mitigation": "Make the migration a rollout precondition and verify it in the deploy pipeline."
    }
  ],
  "overall_risk": "critical",
  "rollout_plan": {
    "strategy": "canary",
    "preconditions": ["Apply and verify the database migration"],
    "stages": [{ "name": "Canary 5%", "audience": "5% of users", "exit_criteria": "Payment success rate within 0.5% of baseline for 24h" }],
    "monitoring": ["..."],
    "rollback_triggers": ["..."],
    "rollback_steps": ["..."]
  },
  "model": "gpt-4o",
  "elapsed_seconds": 21.4
}
```

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | – | Required. Without it the API returns 503. |
| `OPENAI_MODEL` | `gpt-4o` | Any OpenAI chat model that supports structured output |
| `LLM_TIMEOUT_SECONDS` | `60` | Timeout for each LLM call |
| `LLM_MAX_RETRIES` | `2` | Retries for each LLM call |
| `API_KEY` | empty | If set, requests must send `X-API-Key: <value>` |
| `LOG_LEVEL` | `INFO` | Logs the progress and timing of each step |

## Errors

| Status | When |
|---|---|
| 401 | `API_KEY` is set and the header is missing or wrong |
| 422 | The document is under 20 characters or over 20,000 |
| 502 | An LLM step failed. The response names the step (e.g. `analyze_risks`); details go to the server log only. |
| 503 | The server has no `OPENAI_API_KEY` |

## Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

The tests use a fake LLM, so they're free and run in under a second. They check that each step receives the
outputs it depends on, that failures name the right step, and that the API doesn't leak internal errors.
They also cover input limits and the API key check. GitHub Actions runs them on every push.

## Design trade-off: several focused calls vs one big prompt

One large prompt is faster and cheaper but tends to give shallower analysis, and its output is harder to
validate. Separate steps keep each prompt focused, let later steps build on earlier results, and show
exactly where a failure happened. The cost is more tokens and more latency. That's an acceptable trade for
pre-rollout tooling where correctness matters more than speed. Each response includes `elapsed_seconds`, and
the logs record each step's timing, so the latency can be measured rather than guessed.

## Status

Works end to end. Before using it as a shared production service, it would still need:

- [ ] Rate limiting (e.g. `slowapi`) and per-user cost limits
- [ ] Caching of reports for identical documents
- [ ] An evaluation set of real flag documents with expected findings, to compare prompt and model changes
- [ ] Multi-provider support (`ChatAnthropic` / Gemini drop in, because the pipeline only needs `with_structured_output`)

## License

[MIT](LICENSE)
