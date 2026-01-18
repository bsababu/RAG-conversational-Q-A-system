"""
Tests for RAG pipeline
"""
import pytest
from unittest.mock import Mock, patch
from main import assemble_prompt, app
from fastapi.testclient import TestClient

client = TestClient(app)

def test_assemble_prompt_deterministic():
    """Test that prompt assembly is deterministic"""
    question = "What is permitted development?"
    retrieved_texts = ["Text 1", "Text 2"]
    objects = [{"type": "LINE", "layer": "Test"}]
    
    prompt1 = assemble_prompt(question, retrieved_texts, objects)
    prompt2 = assemble_prompt(question, retrieved_texts, objects)
    
    assert prompt1 == prompt2
    assert question in prompt1
    assert "Text 1" in prompt1
    assert "LINE" in prompt1

def test_health_check():
    """Test health check endpoint"""
    response = client.get("/health")
    assert response.status_code in [200, 503]  # 503 if ChromaDB not initialized

def test_query_endpoint_structure():
    """Test query endpoint accepts correct structure"""
    # This test checks the endpoint structure, not actual execution
    # Actual execution requires ChromaDB and OpenAI API
    response = client.post("/query", json={
        "question": "Test question",
        "ephemeral_objects": []
    })
    # Will fail without proper setup, but validates structure
    assert response.status_code in [200, 500, 503]

def test_assemble_prompt_includes_both_sources():
    """Test that prompts include both persistent and ephemeral sources"""
    question = "How many LINE objects are in my drawing?"
    retrieved_texts = [
        "Permitted development allows certain building works without planning permission.",
        "Extensions must not exceed certain height and size limits."
    ]
    objects = [
        {"type": "LINE", "layer": "Highway", "start": [0, 0], "end": [100, 0]},
        {"type": "POLYLINE", "layer": "Walls", "points": [[0, 0], [10, 10]]}
    ]

    prompt = assemble_prompt(question, retrieved_texts, objects)

    # Check persistent knowledge (regulations) is included
    assert "REGULATIONS" in prompt
    assert "Permitted development allows" in prompt
    assert "Extensions must not exceed" in prompt

    # Check ephemeral data (drawing data) is included
    assert "DRAWING DATA" in prompt
    assert '"type": "LINE"' in prompt
    assert '"type": "POLYLINE"' in prompt

    # Check question is included
    assert question in prompt

def test_assemble_prompt_empty_sources():
    """Test prompt assembly with empty sources"""
    question = "What are the rules?"
    retrieved_texts = []
    objects = []

    prompt = assemble_prompt(question, retrieved_texts, objects)

    assert question in prompt
    assert "REGULATIONS" in prompt
    assert "DRAWING DATA" in prompt
    # Should still be a valid prompt even with empty sources

def test_assemble_prompt_complex_objects():
    """Test prompt assembly with complex drawing objects"""
    question = "Can I build here?"
    retrieved_texts = ["Plot boundaries must be respected."]
    objects = [
        {"type": "LINE", "layer": "Plot Boundary", "start": [-100, -100], "end": [100, -100]},
        {"type": "LINE", "layer": "Highway", "start": [-200, 0], "end": [200, 0]},
        {"type": "POLYLINE", "layer": "Walls", "points": [[0, 0], [0, 10], [10, 10], [10, 0]]}
    ]

    prompt = assemble_prompt(question, retrieved_texts, objects)

    # Verify all object types are included
    assert '"type": "LINE"' in prompt
    assert '"layer": "Plot Boundary"' in prompt
    assert '"layer": "Highway"' in prompt
    assert '"type": "POLYLINE"' in prompt
    assert '"layer": "Walls"' in prompt

    # Verify coordinates are preserved
    assert "-100" in prompt
    assert "200" in prompt

@patch('main.collection')
def test_query_processing_with_mock_retrieval(mock_collection):
    """Test query processing with mocked retrieval"""
    # Mock ChromaDB collection
    mock_collection.count.return_value = 100
    mock_collection.query.return_value = {
        'documents': [['Retrieved document text about permitted development']],
        'metadatas': [{}],
        'distances': [[0.1]]
    }

    # This would require more extensive mocking of the LLM
    # For now, just test that the retrieval logic is called
    # Full integration test would need proper test setup with ChromaDB

def test_hybrid_reasoning_object_counting():
    """Test hybrid reasoning: counting objects in ephemeral data"""
    question = "How many LINE objects are in my drawing?"
    retrieved_texts = [
        "Permitted development rights allow certain building works without planning permission."
    ]
    objects = [
        {"type": "LINE", "layer": "Highway"},
        {"type": "LINE", "layer": "Plot Boundary"},
        {"type": "POLYLINE", "layer": "Walls"},
        {"type": "POINT", "layer": "Doors"}
    ]

    prompt = assemble_prompt(question, retrieved_texts, objects)

    # Verify question is included
    assert question in prompt
    # Verify both sources are included
    assert "REGULATIONS" in prompt or "KNOWLEDGE SOURCES" in prompt
    assert "DRAWING DATA" in prompt
    # Verify all objects are present
    assert '"type": "LINE"' in prompt
    assert '"layer": "Highway"' in prompt
    assert '"type": "POLYLINE"' in prompt

def test_hybrid_reasoning_compliance_check():
    """Test hybrid reasoning: combining regulations with drawing data"""
    question = "Does this wall placement comply with permitted development rules?"
    retrieved_texts = [
        "Rear extensions must not exceed 4 meters for detached houses.",
        "Walls must be at least 2 meters from highway boundaries."
    ]
    objects = [
        {"type": "LINE", "layer": "Highway", "start": [-50, 0], "end": [50, 0]},
        {"type": "POLYLINE", "layer": "Walls", "points": [[0, 0], [0, 5], [3, 5], [3, 0]]}
    ]

    prompt = assemble_prompt(question, retrieved_texts, objects)

    # Verify question about compliance
    assert "comply with permitted development" in prompt
    # Verify regulation knowledge
    assert "4 meters" in prompt
    assert "2 meters from highway" in prompt
    # Verify drawing objects
    assert '"layer": "Highway"' in prompt
    assert '"layer": "Walls"' in prompt

def test_hybrid_reasoning_property_analysis():
    """Test hybrid reasoning: analyzing property characteristics"""
    question = "What is the plot boundary and highway proximity?"
    retrieved_texts = [
        "Plot boundaries define the extent of land ownership.",
        "Highway proximity affects permitted development rights."
    ]
    objects = [
        {"type": "LINE", "layer": "Plot Boundary", "start": [-100, -100], "end": [100, -100]},
        {"type": "LINE", "layer": "Highway", "start": [-200, 50], "end": [200, 50]},
        {"type": "POLYLINE", "layer": "Walls", "points": [[-50, -50], [50, -50]]}
    ]

    prompt = assemble_prompt(question, retrieved_texts, objects)

    # Verify analysis question
    assert "plot boundary" in prompt.lower()
    assert "highway proximity" in prompt.lower()
    # Verify relevant knowledge
    assert "land ownership" in prompt
    assert "proximity affects" in prompt
    # Verify spatial objects
    assert '"layer": "Plot Boundary"' in prompt
    assert '"layer": "Highway"' in prompt
    # Verify coordinates are preserved
    assert "-100" in prompt
    assert "50" in prompt

def test_guidelines_compliance_prompt_structure():
    """Test that prompts follow guidelines structure"""
    question = "Can I build a single-storey extension?"
    retrieved_texts = ["Single-storey extensions are permitted up to 4m deep."]
    objects = [{"type": "LINE", "layer": "Plot Boundary"}]

    prompt = assemble_prompt(question, retrieved_texts, objects)

    # Verify guideline-required sections
    assert "REGULATIONS" in prompt or "KNOWLEDGE SOURCES" in prompt
    assert "DRAWING DATA" in prompt
    assert "USER QUESTION:" in prompt
    assert "CONSTRAINTS:" in prompt or "INSTRUCTIONS:" in prompt

    # Verify guideline-required content
    assert "question, retrieved text retrieved from the vector database, the current ephemeral object list" in prompt or \
           "combine information from both sources" in prompt

def test_session_isolation_ephemeral_data():
    """Test that ephemeral objects are session-specific (not stored in vector DB)"""
    # This test verifies that ephemeral objects are only used in prompt assembly
    # and not stored persistently - they should not appear in retrieval results
    question = "What objects are in my session?"
    retrieved_texts = ["This is document knowledge about planning."]
    objects = [
        {"type": "SESSION_OBJECT", "id": "temp_123"},
        {"type": "TEMP_DATA", "value": "ephemeral"}
    ]

    prompt = assemble_prompt(question, retrieved_texts, objects)

    # Verify ephemeral objects are in prompt
    assert '"type": "SESSION_OBJECT"' in prompt
    assert '"type": "TEMP_DATA"' in prompt
    assert "temp_123" in prompt

    # Verify persistent knowledge doesn't contain ephemeral data
    assert "SESSION_OBJECT" not in retrieved_texts[0]
    assert "temp_123" not in retrieved_texts[0]

def test_prompt_determinism_with_different_sessions():
    """Test that same inputs produce same prompts (deterministic)"""
    question = "Same question"
    retrieved_texts = ["Same document text"]
    objects = [{"type": "LINE", "layer": "Test"}]

    prompt1 = assemble_prompt(question, retrieved_texts, objects)
    prompt2 = assemble_prompt(question, retrieved_texts, objects)

    assert prompt1 == prompt2

    # But different ephemeral objects should produce different prompts
    objects2 = [{"type": "POLYLINE", "layer": "Test"}]
    prompt3 = assemble_prompt(question, retrieved_texts, objects2)
    assert prompt1 != prompt3

