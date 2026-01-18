"""
Tests for agentic module - query classification, object analysis, and document matching
"""
import pytest
from unittest.mock import Mock
from agentic import _classify_query, _analyze_objects, _match_objects_to_document, plan_and_execute


class TestQueryClassification:
    """Test deterministic query classification"""
    
    def test_classify_assessment_query(self):
        """Test identification of assessment queries"""
        question = "Can I build an extension with these measurements?"
        result = _classify_query(question)
        assert result == "assessment"
    
    def test_classify_assessment_query_size(self):
        """Test assessment query with size keywords"""
        question = "Will this size comply with regulations?"
        result = _classify_query(question)
        assert result == "assessment"
    
    def test_classify_assessment_query_is_permitted(self):
        """Test assessment query with 'is this permitted' phrase"""
        question = "Is this permitted development?"
        result = _classify_query(question)
        assert result == "assessment"
    
    def test_classify_assessment_multiple_keywords(self):
        """Test assessment query with multiple assessment keywords"""
        question = "Can I build this? Will it comply? What about the measurements?"
        result = _classify_query(question)
        assert result == "assessment"
    
    def test_classify_information_query(self):
        """Test identification of information queries"""
        question = "What does permitted development mean?"
        result = _classify_query(question)
        assert result == "information"
    
    def test_classify_information_explain(self):
        """Test information query with explain keyword"""
        question = "Explain the guidelines for extensions"
        result = _classify_query(question)
        assert result == "information"
    
    def test_classify_information_rules(self):
        """Test information query with rules keyword"""
        question = "What are the rules for height limits?"
        result = _classify_query(question)
        assert result == "information"
    
    def test_classify_information_requirement(self):
        """Test information query with requirement keyword"""
        question = "Tell me the requirements for this work"
        result = _classify_query(question)
        assert result == "information"
    
    def test_classify_clarification_neutral(self):
        """Test clarification query with no strong keywords"""
        question = "Hello"
        result = _classify_query(question)
        assert result == "clarification"
    
    def test_classify_clarification_balanced(self):
        """Test clarification query with balanced keywords"""
        question = "Can you explain if this is allowed?"
        result = _classify_query(question)
        assert result == "clarification"
    
    def test_classify_case_insensitive(self):
        """Test that classification is case-insensitive"""
        question1 = "CAN I BUILD THIS?"
        question2 = "can i build this?"
        assert _classify_query(question1) == _classify_query(question2)
    
    def test_classify_empty_question(self):
        """Test classification with empty question"""
        result = _classify_query("")
        assert result == "clarification"
    
    def test_classify_none_question(self):
        """Test classification with None question"""
        result = _classify_query(None)
        assert result == "clarification"


class TestObjectAnalysis:
    """Test object list analysis functionality"""
    
    def test_analyze_empty_objects(self):
        """Test analysis of empty object list"""
        result = _analyze_objects([])
        assert result["count"] == 0
        assert result["types"] == []
        assert result["has_measurements"] is False
    
    def test_analyze_single_object(self):
        """Test analysis of single object"""
        objects = [{"type": "LINE", "layer": "Test"}]
        result = _analyze_objects(objects)
        assert result["count"] == 1
        assert "LINE" in result["types"]
    
    def test_analyze_multiple_objects_same_type(self):
        """Test analysis with multiple objects of same type"""
        objects = [
            {"type": "LINE", "layer": "Test"},
            {"type": "LINE", "layer": "Test2"}
        ]
        result = _analyze_objects(objects)
        assert result["count"] == 2
        assert result["types"] == ["LINE"]
        assert result["type_distribution"]["LINE"] == 2
    
    def test_analyze_multiple_objects_mixed_types(self):
        """Test analysis with multiple object types"""
        objects = [
            {"type": "LINE", "layer": "Walls"},
            {"type": "POLYLINE", "layer": "Boundary"},
            {"type": "CIRCLE", "layer": "Features"}
        ]
        result = _analyze_objects(objects)
        assert result["count"] == 3
        assert len(result["types"]) == 3
        assert "LINE" in result["types"]
        assert "POLYLINE" in result["types"]
        assert "CIRCLE" in result["types"]
    
    def test_analyze_type_distribution(self):
        """Test type distribution counting"""
        objects = [
            {"type": "LINE", "layer": "A"},
            {"type": "LINE", "layer": "B"},
            {"type": "CIRCLE", "layer": "C"}
        ]
        result = _analyze_objects(objects)
        assert result["type_distribution"]["LINE"] == 2
        assert result["type_distribution"]["CIRCLE"] == 1
    
    def test_analyze_with_measurements(self):
        """Test detection of measurement fields"""
        objects = [
            {"type": "LINE", "start": [0, 0], "end": [10, 10]}
        ]
        result = _analyze_objects(objects)
        assert result["has_measurements"] is True
    
    def test_analyze_with_width_height(self):
        """Test detection of width/height fields"""
        objects = [
            {"type": "RECT", "width": 100, "height": 50}
        ]
        result = _analyze_objects(objects)
        assert result["has_measurements"] is True
    
    def test_analyze_with_area_depth(self):
        """Test detection of area/depth fields"""
        objects = [
            {"type": "POLYGON", "area": 1000, "depth": 5}
        ]
        result = _analyze_objects(objects)
        assert result["has_measurements"] is True
    
    def test_analyze_without_measurements(self):
        """Test objects without measurement fields"""
        objects = [
            {"type": "LABEL", "text": "Test"}
        ]
        result = _analyze_objects(objects)
        assert result["has_measurements"] is False
    
    def test_analyze_unknown_type(self):
        """Test handling of objects with missing type"""
        objects = [
            {"layer": "Test"}
        ]
        result = _analyze_objects(objects)
        assert "unknown" in result["types"]


class TestDocumentMatching:
    """Test matching object types against document corpus"""
    
    def test_match_empty_objects(self):
        """Test matching with empty object list"""
        mock_collection = Mock()
        result = _match_objects_to_document([], mock_collection)
        assert result["matched"] == []
        assert result["unmatched"] == []
    
    def test_match_objects_found_in_document(self):
        """Test objects matching document content"""
        objects = [
            {"type": "extension", "layer": "Planning"}
        ]
        mock_collection = Mock()
        mock_collection.get.return_value = {
            "documents": [["Extensions must not exceed height limits", "Permitted development allows extensions"]]
        }
        
        result = _match_objects_to_document(objects, mock_collection)
        assert "extension" in result["matched"]
    
    def test_match_objects_not_found_in_document(self):
        """Test objects not found in document"""
        objects = [
            {"type": "helipads", "layer": "Features"}
        ]
        mock_collection = Mock()
        mock_collection.get.return_value = {
            "documents": [["Extensions are allowed", "Roofs must be covered"]]
        }
        
        result = _match_objects_to_document(objects, mock_collection)
        assert "helipads" in result["unmatched"]
    
    def test_match_mixed_objects(self):
        """Test mix of matched and unmatched objects"""
        objects = [
            {"type": "extension", "layer": "A"},
            {"type": "incompleteporch", "layer": "B"}
        ]
        mock_collection = Mock()
        mock_collection.get.return_value = {
            "documents": [["Extensions are permitted", "Porches require planning permission"]]
        }
        
        result = _match_objects_to_document(objects, mock_collection)
        assert "extension" in result["matched"]
        assert "incompleteporch" not in result["matched"]
    
    def test_match_case_insensitive(self):
        """Test that matching is case-insensitive"""
        objects = [
            {"type": "EXTENSION", "layer": "A"}
        ]
        mock_collection = Mock()
        mock_collection.get.return_value = {
            "documents": [["extensions are permitted"]]
        }
        
        result = _match_objects_to_document(objects, mock_collection)
        assert "EXTENSION" in result["matched"] or "extension" in result["matched"]
    
    def test_match_empty_document(self):
        """Test matching against empty document"""
        objects = [
            {"type": "extension", "layer": "A"}
        ]
        mock_collection = Mock()
        mock_collection.get.return_value = {"documents": [[]]}
        
        result = _match_objects_to_document(objects, mock_collection)
        assert "extension" in result["unmatched"]
    
    def test_match_collection_error(self):
        """Test graceful handling of collection errors"""
        objects = [{"type": "extension"}]
        mock_collection = Mock()
        mock_collection.get.side_effect = Exception("Collection error")
        
        result = _match_objects_to_document(objects, mock_collection)
        assert result["matched"] == []
        # When collection errors, unmatched contains the object types
        assert "extension" in result["unmatched"]
    
    def test_match_duplicate_types(self):
        """Test that matched types are deduplicated"""
        objects = [
            {"type": "extension", "layer": "A"},
            {"type": "extension", "layer": "B"}
        ]
        mock_collection = Mock()
        mock_collection.get.return_value = {
            "documents": [["Extensions are permitted"]]
        }
        
        result = _match_objects_to_document(objects, mock_collection)
        assert result["matched"].count("extension") == 1


class TestPlanAndExecute:
    """Test agentic plan and execute orchestration"""
    
    def test_plan_verify_action(self):
        """Test that verify action is triggered"""
        question = "Verify my objects against the document"
        objects = [{"type": "extension"}]
        mock_collection = Mock()
        mock_collection.get.return_value = {"documents": [[]]}
        
        # Mock the verification function
        import agentic
        original_verify = agentic.verify_objects_against_chroma
        agentic.verify_objects_against_chroma = Mock(return_value=[])
        
        try:
            result = plan_and_execute(question, objects, mock_collection)
            assert result["action"] == "verify"
            assert "issues" in result
            assert "summary" in result
        finally:
            agentic.verify_objects_against_chroma = original_verify
    
    def test_plan_analyze_action(self):
        """Test that analyze action is triggered"""
        question = "How many objects do I have?"
        objects = [
            {"type": "LINE"},
            {"type": "CIRCLE"}
        ]
        mock_collection = Mock()
        
        result = plan_and_execute(question, objects, mock_collection)
        assert result["action"] == "analyze"
        assert "objects" in result
        assert "document_match" in result
        assert result["objects"]["count"] == 2
    
    def test_plan_analyze_count_keyword(self):
        """Test analyze action with count keyword"""
        question = "Count the objects in my drawing"
        objects = [{"type": "LINE"}]
        mock_collection = Mock()
        
        result = plan_and_execute(question, objects, mock_collection)
        assert result["action"] == "analyze"
    
    def test_plan_analyze_structure_keyword(self):
        """Test analyze action with structure keyword"""
        question = "Show me the structure of my objects"
        objects = [{"type": "LINE"}, {"type": "CIRCLE"}]
        mock_collection = Mock()
        
        result = plan_and_execute(question, objects, mock_collection)
        assert result["action"] == "analyze"
    
    def test_plan_classify_action(self):
        """Test that classify action is triggered"""
        question = "What type of query is this?"
        objects = []
        mock_collection = Mock()
        
        result = plan_and_execute(question, objects, mock_collection)
        assert result["action"] == "classify"
        assert "query_type" in result
        assert "recommendation" in result
    
    def test_plan_classify_kind_keyword(self):
        """Test classify action with 'kind of' keyword"""
        question = "What kind of query should I ask?"
        objects = []
        mock_collection = Mock()
        
        result = plan_and_execute(question, objects, mock_collection)
        assert result["action"] == "classify"
    
    def test_plan_no_action(self):
        """Test default behavior when no action matches"""
        question = "Tell me about permitted development"
        objects = []
        mock_collection = Mock()
        
        result = plan_and_execute(question, objects, mock_collection)
        assert result["action"] == "none"
        assert "recommendation" in result
    
    def test_plan_verify_priority_over_others(self):
        """Test that verify takes priority"""
        question = "Check and verify how many objects I have"
        objects = [{"type": "LINE"}]
        mock_collection = Mock()
        mock_collection.get.return_value = {"documents": [[]]}
        
        import agentic
        original_verify = agentic.verify_objects_against_chroma
        agentic.verify_objects_against_chroma = Mock(return_value=[])
        
        try:
            result = plan_and_execute(question, objects, mock_collection)
            assert result["action"] == "verify"
        finally:
            agentic.verify_objects_against_chroma = original_verify
    
    def test_plan_analyze_empty_objects(self):
        """Test analyze with empty objects falls back to none"""
        question = "How many objects?"
        objects = []
        mock_collection = Mock()
        
        result = plan_and_execute(question, objects, mock_collection)
        assert result["action"] == "none"
    
    def test_plan_verify_summary_includes_count(self):
        """Test verify action summary format"""
        question = "validate my objects"
        objects = [{"type": "extension"}]
        mock_collection = Mock()
        mock_collection.get.return_value = {"documents": [[]]}
        
        import agentic
        original_verify = agentic.verify_objects_against_chroma
        agentic.verify_objects_against_chroma = Mock(return_value=[
            {"index": 0, "issue": "test"}
        ])
        
        try:
            result = plan_and_execute(question, objects, mock_collection)
            assert "1 object(s) with potential issues" in result["summary"]
        finally:
            agentic.verify_objects_against_chroma = original_verify
    
    def test_plan_analyze_summary_format(self):
        """Test analyze action summary format"""
        question = "how many objects are in my drawing"
        objects = [
            {"type": "LINE"},
            {"type": "CIRCLE"}
        ]
        mock_collection = Mock()
        mock_collection.get.return_value = {"documents": [["line", "circle"]]}
        
        result = plan_and_execute(question, objects, mock_collection)
        assert result["action"] == "analyze"
        assert "summary" in result
        assert "total" in result["summary"]
