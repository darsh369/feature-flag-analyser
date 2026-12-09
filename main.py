"""
main.py

FastAPI app.

    uvicorn main:app --reload        ->  http://localhost:8000/docs
"""

import logging
import os
import secrets
from functools import lru_cache
from typing import Any, Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException

from orchestrator import ConfigError, analyze_feature_impact, build_llm, model_name
from pipeline import StepError
from schemas import AnalysisRequest, ImpactReport

load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
log = logging.getLogger("analyser")

app = FastAPI(
    title="Feature Flag Analyser",
    description="Multi-step LLM pipeline that turns feature flag documentation into a structured impact report.",
    version="2.0.0",
)


@lru_cache(maxsize=1)
def _cached_llm() -> Any:
    return build_llm()


def get_llm() -> Any:
    """One shared client for all requests (reuses its HTTP connection pool). Overridden in tests."""
    try:
        return _cached_llm()
    except ConfigError as exc:
        log.error("Configuration error: %s", exc)
        raise HTTPException(status_code=503, detail="The analyser is not configured on this server.")


def require_api_key(x_api_key: Optional[str] = Header(default=None)) -> None:
    """If API_KEY is set, callers must send it in the X-API-Key header. Unset = open (local use)."""
    expected = os.getenv("API_KEY")
    if expected and not (x_api_key and secrets.compare_digest(x_api_key, expected)):
        raise HTTPException(status_code=401, detail="Missing or invalid X-API-Key header.")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/analyze-flag", response_model=ImpactReport, dependencies=[Depends(require_api_key)])
async def analyze_flag(request: AnalysisRequest, llm: Any = Depends(get_llm)) -> ImpactReport:
    """
    Returns an impact report for the feature flag described in `document_content`.

    1. Extract context  2. Map affected areas + 3. Simulate ON / OFF / mid-rollout (in parallel)
    4. Analyse risks  5. Plan rollout and rollback
    """
    try:
        return await analyze_feature_impact(request.document_content, llm, model=model_name())
    except StepError as exc:
        # Full details go to the server log only; the client gets the failing step and nothing internal.
        log.error("Analysis failed at %s", exc.step, exc_info=exc.cause)
        raise HTTPException(
            status_code=502,
            detail=f"Analysis failed at step '{exc.step}'. The language model call did not succeed; please retry.",
        )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
