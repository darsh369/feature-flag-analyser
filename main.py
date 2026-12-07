"""
main.py

FastAPI application — single endpoint that triggers the agentic pipeline.

Run:
    uvicorn main:app --reload

Test:
    curl -X POST http://localhost:8000/analyze-flag \
      -H "Content-Type: application/json" \
      -d '{"document_content": "Feature Flag: NEW_CHECKOUT_FLOW. ..."}'
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv

from schemas import ImpactReport
from orchestrator import analyze_feature_impact

# Load API keys from .env file
load_dotenv()

app = FastAPI(
    title="Feature Flag Impact Analyser",
    description="Agentic AI pipeline that analyses feature flag documentation and returns a structured impact report.",
    version="1.0.0",
)


# ── Request body ──────────────────────────────────────────────────────────────
class AnalysisRequest(BaseModel):
    document_content: str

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


# ── Health check ──────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok"}


# ── Main endpoint ─────────────────────────────────────────────────────────────
@app.post("/analyze-flag", response_model=ImpactReport)
async def trigger_analysis(request: AnalysisRequest):
    """
    Accepts feature flag documentation and returns a structured impact report.

    The pipeline runs 5 sequential reasoning steps:
    1. Extract context from the document
    2. Map all affected system areas
    3. Simulate FLAG ON vs FLAG OFF scenarios
    4. Identify risks and dependencies
    5. Generate a rollout and rollback plan
    """
    if not request.document_content.strip():
        raise HTTPException(status_code=400, detail="document_content cannot be empty.")

    # orchestrator is fully async — awaited correctly here
    return await analyze_feature_impact(request.document_content)


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
