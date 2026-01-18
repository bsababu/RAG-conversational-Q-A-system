"""
Tests for verification module - checking objects against ChromaDB documents
"""
import pytest
from unittest.mock import Mock
from verification import verify_objects_against_chroma, _normalize


class TestNormalize:
    """Test string normalization helper"""
    
    def test_normalize_converts_to_lowercase(self):
        """Test lowercase conversion"""
        result = _normalize("EXTENSION")
        assert result == "extension"
    
    def test_normalize_strips_whitespace(self):
        """Test whitespace stripping"""
        result = _normalize("  extension  ")
        assert result == "extension"
    
    def test_normalize_none_returns_empty(self):
        """Test None handling"""
        result = _normalize(None)
        assert result == ""
    
    def test_normalize_empty_string(self):
        """Test empty string handling"""
        result = _normalize("")
        assert result == ""
    
    def test_normalize_combined(self):
        """Test combined normalization"""
        result = _normalize("  EXTENSION WORKS  ")
        assert result == "extension works"


class TestVerifyObjectsAgainstChroma:
    """Test object verification against ChromaDB collection"""
    
    def test_verify_requires_collection(self):
        """Test that collection parameter is required"""
        with pytest.raises(ValueError):
            verify_objects_against_chroma([{"type": "extension"}], collection=None)
    
    def test_verify_empty_objects(self):
        """Test verification of empty object list"""
        mock_collection = Mock()
        mock_collection.get.return_value = {"documents": [["Some text"]]}
        
        issues = verify_objects_against_chroma([], mock_collection)
        assert issues == []
    
    def test_verify_single_object_found(self):
        """Test object type found in documents"""
        objects = [{"type": "extension"}]
        mock_collection = Mock()
        mock_collection.get.return_value = {
            "documents": [["Extensions are permitted under certain conditions"]]
        }
        
        issues = verify_objects_against_chroma(objects, mock_collection)
        assert len(issues) == 0
    
    def test_verify_single_object_not_found(self):
        """Test object type not found in documents"""
        objects = [{"type": "extension"}]
        mock_collection = Mock()
        mock_collection.get.return_value = {
            "documents": [["Rules about roofs and walls"]]
        }
        
        issues = verify_objects_against_chroma(objects, mock_collection)
        assert len(issues) == 1
        assert issues[0]["issue"] == "no_supporting_text"
        assert issues[0]["index"] == 0
        assert "extension" in issues[0]["reason"]
    
    def test_verify_multiple_objects_all_found(self):
        """Test multiple objects all found in documents"""
        objects = [
            {"type": "extension"},
            {"type": "roof"}
        ]
        mock_collection = Mock()
        mock_collection.get.return_value = {
            "documents": [["Extensions and roofs must comply"]]
        }
        
        issues = verify_objects_against_chroma(objects, mock_collection)
        assert len(issues) == 0
    
    def test_verify_multiple_objects_some_found(self):
        """Test multiple objects with mixed results"""
        objects = [
            {"type": "extension"},
            {"type": "helipad"}
        ]
        mock_collection = Mock()
        mock_collection.get.return_value = {
            "documents": [["Extensions are permitted"]]
        }
        
        issues = verify_objects_against_chroma(objects, mock_collection)
        assert len(issues) == 1
        assert issues[0]["index"] == 1
        assert "helipad" in issues[0]["reason"]
    
    def test_verify_multiple_objects_none_found(self):
        """Test multiple objects none found in documents"""
        objects = [
            {"type": "extension"},
            {"type": "helipad"}
        ]
        mock_collection = Mock()
        mock_collection.get.return_value = {
            "documents": [["Garden rules and fence regulations"]]
        }
        
        issues = verify_objects_against_chroma(objects, mock_collection)
        assert len(issues) == 2
    
    def test_verify_case_insensitive(self):
        """Test case-insensitive matching"""
        objects = [{"type": "EXTENSION"}]
        mock_collection = Mock()
        mock_collection.get.return_value = {
            "documents": [["extensions are allowed"]]
        }
        
        issues = verify_objects_against_chroma(objects, mock_collection)
        assert len(issues) == 0
    
    def test_verify_with_label_field(self):
        """Test verification using label field if type not found"""
        objects = [{"label": "permitted work"}]
        mock_collection = Mock()
        mock_collection.get.return_value = {
            "documents": [["Permitted work includes extensions"]]
        }
        
        issues = verify_objects_against_chroma(objects, mock_collection)
        assert len(issues) == 0
    
    def test_verify_with_name_field(self):
        """Test verification using name field as fallback"""
        objects = [{"name": "building work"}]
        mock_collection = Mock()
        mock_collection.get.return_value = {
            "documents": [["Building work must comply"]]
        }
        
        issues = verify_objects_against_chroma(objects, mock_collection)
        assert len(issues) == 0
    
    def test_verify_type_preferred_over_label(self):
        """Test that type is checked before label"""
        objects = [
            {"type": "extension", "label": "nonexistent"}
        ]
        mock_collection = Mock()
        mock_collection.get.return_value = {
            "documents": [["Extensions are allowed"]]
        }
        
        issues = verify_objects_against_chroma(objects, mock_collection)
        assert len(issues) == 0
    
    def test_verify_empty_documents(self):
        """Test verification with empty documents"""
        objects = [{"type": "extension"}]
        mock_collection = Mock()
        mock_collection.get.return_value = {"documents": [[]]}
        
        issues = verify_objects_against_chroma(objects, mock_collection)
        assert len(issues) == 1
        assert issues[0]["issue"] == "no_supporting_text"
    
    def test_verify_no_documents_key(self):
        """Test verification when documents key missing"""
        objects = [{"type": "extension"}]
        mock_collection = Mock()
        mock_collection.get.return_value = {}
        
        issues = verify_objects_against_chroma(objects, mock_collection)
        assert len(issues) == 1
    
    def test_verify_nested_documents_structure(self):
        """Test handling of nested document lists"""
        objects = [{"type": "extension"}]
        mock_collection = Mock()
        mock_collection.get.return_value = {
            "documents": [
                ["Extensions are allowed"],
                ["Roofs must be covered"]
            ]
        }
        
        issues = verify_objects_against_chroma(objects, mock_collection)
        assert len(issues) == 0
    
    def test_verify_mixed_nested_non_nested(self):
        """Test handling of mixed nested structures"""
        objects = [{"type": "extension"}]
        mock_collection = Mock()
        mock_collection.get.return_value = {
            "documents": [
                ["Extensions are permitted"],
                "This is a string not a list"
            ]
        }
        
        issues = verify_objects_against_chroma(objects, mock_collection)
        assert len(issues) == 0
    
    def test_verify_collection_error_handling(self):
        """Test graceful handling of collection errors"""
        objects = [{"type": "extension"}]
        mock_collection = Mock()
        mock_collection.get.side_effect = Exception("Collection error")
        
        with pytest.raises(Exception):
            verify_objects_against_chroma(objects, mock_collection)
    
    def test_verify_issue_structure(self):
        """Test that issue has correct structure"""
        objects = [{"type": "extension", "layer": "Planning"}]
        mock_collection = Mock()
        mock_collection.get.return_value = {"documents": [["Roofs only"]]}
        
        issues = verify_objects_against_chroma(objects, mock_collection)
        assert len(issues) == 1
        issue = issues[0]
        assert "index" in issue
        assert "object" in issue
        assert "issue" in issue
        assert "reason" in issue
        assert issue["index"] == 0
        assert issue["object"] == objects[0]
        assert issue["issue"] == "no_supporting_text"
    
    def test_verify_multiple_words_in_type(self):
        """Test object types with multiple words"""
        objects = [{"type": "permitted development"}]
        mock_collection = Mock()
        mock_collection.get.return_value = {
            "documents": [["Permitted development allows certain works"]]
        }
        
        issues = verify_objects_against_chroma(objects, mock_collection)
        assert len(issues) == 0
    
    def test_verify_substring_matching(self):
        """Test that matching uses substring search"""
        objects = [{"type": "extension"}]
        mock_collection = Mock()
        mock_collection.get.return_value = {
            "documents": [["This extension to the building is significant"]]
        }
        
        issues = verify_objects_against_chroma(objects, mock_collection)
        assert len(issues) == 0
    
    def test_verify_object_index_preserved(self):
        """Test that object indices are preserved in issues"""
        objects = [
            {"type": "found"},
            {"type": "notfound"},
            {"type": "alsonotfound"}
        ]
        mock_collection = Mock()
        mock_collection.get.return_value = {
            "documents": [["found is here"]]
        }
        
        issues = verify_objects_against_chroma(objects, mock_collection)
        assert len(issues) == 2
        indices = [issue["index"] for issue in issues]
        assert 1 in indices
        assert 2 in indices
    
    def test_verify_whitespace_in_documents(self):
        """Test handling of whitespace in documents"""
        objects = [{"type": "extension"}]
        mock_collection = Mock()
        mock_collection.get.return_value = {
            "documents": [["  EXTENSION  \n  works  "]]
        }
        
        issues = verify_objects_against_chroma(objects, mock_collection)
        assert len(issues) == 0
    
    def test_verify_special_characters_in_type(self):
        """Test handling of special characters in object types"""
        objects = [{"type": "extension-works"}]
        mock_collection = Mock()
        mock_collection.get.return_value = {
            "documents": [["extension-works are allowed"]]
        }
        
        issues = verify_objects_against_chroma(objects, mock_collection)
        assert len(issues) == 0
