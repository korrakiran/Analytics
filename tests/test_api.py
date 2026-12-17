import asyncio
from contextlib import asynccontextmanager

from fastapi.testclient import TestClient

from analytics import app as api


@asynccontextmanager
async def fake_lifespan(application):
    application.state.key = "secret"
    application.state.active = 0
    application.state.pool = object()
    application.state.model = object()
    yield


def test_api_auth_overload_and_success(monkeypatch):
    monkeypatch.setattr(api.app.router, "lifespan_context", fake_lifespan)

    async def fake_run(question, tenant, pool, model):
        assert question == "revenue" and tenant == "acme"
        return {"status": "ok", "rows": [{"revenue": "2500"}]}

    monkeypatch.setattr(api, "run_analysis", fake_run)
    with TestClient(api.app) as client:
        body = {"question": "revenue", "tenant": "acme"}
        assert client.post("/query", json=body).status_code == 401
        assert (
            client.post(
                "/query", json=body, headers={"Authorization": "Bearer wrong"}
            ).status_code
            == 401
        )
        response = client.post(
            "/query", json=body, headers={"Authorization": "Bearer secret"}
        )
        assert response.status_code == 200
        assert response.json()["rows"][0]["revenue"] == "2500"
        api.app.state.active = api.MAX_INFLIGHT
        assert (
            client.post(
                "/query", json=body, headers={"Authorization": "Bearer secret"}
            ).status_code
            == 429
        )
        assert client.get("/live").status_code == 200


def test_api_timeout_releases_slot(monkeypatch):
    monkeypatch.setattr(api.app.router, "lifespan_context", fake_lifespan)
    monkeypatch.setattr(api, "DEADLINE_SECONDS", 0.01)

    async def slow(*args):
        await asyncio.sleep(1)

    monkeypatch.setattr(api, "run_analysis", slow)
    with TestClient(api.app) as client:
        response = client.post(
            "/query",
            json={"question": "revenue", "tenant": "acme"},
            headers={"Authorization": "Bearer secret"},
        )
        assert response.status_code == 504
        assert api.app.state.active == 0
