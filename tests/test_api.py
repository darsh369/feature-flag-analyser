import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402
from schemas import RiskList  # noqa: E402
from tests.fakes import FakeLLM  # noqa: E402

DOC = {"document_content": "Feature Flag: NEW_CHECKOUT_FLOW. Requires database migration before enabling."}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)
    fake = FakeLLM()
    main.app.dependency_overrides[main.get_llm] = lambda: fake
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_analyze_returns_report(client):
    res = client.post("/analyze-flag", json=DOC)
    assert res.status_code == 200
    body = res.json()
    assert body["overall_risk"] == "critical"
    assert body["rollout_plan"]["strategy"] == "canary"


def test_short_input_is_422(client):
    assert client.post("/analyze-flag", json={"document_content": "hi"}).status_code == 422


def test_step_failure_is_502_without_internal_details(client):
    main.app.dependency_overrides[main.get_llm] = lambda: FakeLLM(fail_on=[RiskList])
    res = client.post("/analyze-flag", json=DOC)
    assert res.status_code == 502
    assert "analyze_risks" in res.json()["detail"]
    assert "secret-internal-detail" not in res.text


def test_api_key_required_when_configured(client, monkeypatch):
    monkeypatch.setenv("API_KEY", "s3cret")
    assert client.post("/analyze-flag", json=DOC).status_code == 401
    assert client.post("/analyze-flag", json=DOC, headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.post("/analyze-flag", json=DOC, headers={"X-API-Key": "s3cret"}).status_code == 200


def test_missing_openai_key_is_503(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("API_KEY", raising=False)
    main._cached_llm.cache_clear()
    res = TestClient(main.app).post("/analyze-flag", json=DOC)
    assert res.status_code == 503
    main._cached_llm.cache_clear()
