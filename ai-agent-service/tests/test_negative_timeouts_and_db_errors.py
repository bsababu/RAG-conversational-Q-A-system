import pytest
import asyncio
from fastapi.testclient import TestClient

import main as ai_main

client = TestClient(ai_main.app)


def make_payload():
    return {
        "question": "Test timeout",
        "ephemeral_objects": [{"type": "LINE", "layer": "Test"}]
    }


def test_llm_timeout_returns_504(monkeypatch):
    # Patch llm.ainvoke to sleep longer than the timeout
    async def slow_ainvoke(prompt):
        await asyncio.sleep(ai_main.QUERY_TIMEOUT_SECONDS + 1)
        class R:
            content = "slow"
        return R()

    monkeypatch.setattr(ai_main.llm, 'ainvoke', slow_ainvoke)

    resp = client.post('/query', json=make_payload())
    assert resp.status_code == 504
    response_data = resp.json()
    error_msg = response_data.get('detail', '') or response_data.get('error', '')
    assert 'timeout' in error_msg.lower()


def test_chromadb_query_error_returns_500(monkeypatch):
    # Patch collection.query to raise an exception
    def bad_query(*args, **kwargs):
        raise Exception("chroma error")

    monkeypatch.setattr(ai_main.collection, 'query', bad_query)

    # Patch llm to a fast responder so we get past LLM stage if it were called
    async def fast_ainvoke(prompt):
        class R:
            content = "ok"
        return R()

    monkeypatch.setattr(ai_main.llm, 'ainvoke', fast_ainvoke)

    resp = client.post('/query', json=make_payload())
    # Should return 500 due to internal error
    assert resp.status_code == 500
    response_data = resp.json()
    error_msg = response_data.get('detail', '') or response_data.get('error', '')
    assert 'internal' in error_msg.lower() or 'error' in error_msg.lower()
