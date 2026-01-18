import pytest
from fastapi.testclient import TestClient

from main import app, assemble_prompt

client = TestClient(app)


def test_query_does_not_persist_ephemeral(monkeypatch):
    # Patch collection.query to return empty documents
    import main as ai_main

    def fake_query(query_embeddings=None, n_results=1):
        return {'documents': [[]], 'ids': [[]]}

    ai_main.collection.query = fake_query

    # Patch llm.ainvoke to return a simple object with content
    class FakeResp:
        def __init__(self, content):
            self.content = content

    async def fake_ainvoke(prompt):
        return FakeResp("fake-answer")

    ai_main.llm.ainvoke = fake_ainvoke

    # Ensure collection.add is not present or not called during query
    called = {'add': False}

    def fake_add(*args, **kwargs):
        called['add'] = True

    # Some setups may not have add; assign safely
    try:
        ai_main.collection.add = fake_add
    except Exception:
        pass

    payload = {
        "question": "Count LINE objects",
        "ephemeral_objects": [{"type": "LINE", "layer": "Test", "start": [0,0], "end": [1,1]}]
    }

    resp = client.post('/query', json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert 'answer' in data

    # Verify collection.add was not called
    assert called['add'] is False
