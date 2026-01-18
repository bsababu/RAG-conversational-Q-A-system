import pytest
from fastapi.testclient import TestClient

import main as backend_main

client = TestClient(backend_main.app)


def register_user(email="neg@test.com"):
    resp = client.post("/register", json={"email": email, "password": "testpass123"})
    assert resp.status_code == 200
    return resp.json()["access_token"]


def test_ai_agent_timeout_returns_504(monkeypatch):
    token = register_user("timeout@test.com")
    headers = {"Authorization": f"Bearer {token}"}

    async def fake_call_ai_agent(question, objs, request_id):
        raise backend_main.HTTPException(status_code=504, detail="AI Agent service timeout")

    monkeypatch.setattr(backend_main, 'call_ai_agent', fake_call_ai_agent)

    resp = client.post("/query", headers=headers, json={"question": "Will timeout", "objects": None})
    assert resp.status_code == 504
    assert "AI Agent service timeout" in resp.json().get('error', '')


def test_ai_agent_unavailable_returns_503(monkeypatch):
    token = register_user("unavail@test.com")
    headers = {"Authorization": f"Bearer {token}"}

    async def fake_call_ai_agent(question, objs, request_id):
        raise backend_main.HTTPException(status_code=503, detail="AI Agent unavailable")

    monkeypatch.setattr(backend_main, 'call_ai_agent', fake_call_ai_agent)

    resp = client.post("/query", headers=headers, json={"question": "Service down", "objects": None})
    assert resp.status_code == 503
    assert "AI Agent unavailable" in resp.json().get('error', '')
