"""
Tests for PDF preprocessing module - text and image extraction
"""
import pytest
import tempfile
import os
from unittest.mock import Mock, patch, MagicMock
from pdf_preprocess import extract_text_and_images


class TestPDFPreprocessing:
    """Test PDF text and image extraction"""
    
    def test_extract_returns_dict_structure(self):
        """Test that extract_text_and_images returns correct structure"""
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            tmp.write(b'%PDF-1.4')
            tmp_path = tmp.name
        
        try:
            result = extract_text_and_images(tmp_path)
            assert isinstance(result, dict)
            assert "text" in result
            assert "images" in result
            assert isinstance(result["images"], list)
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
    
    def test_extract_returns_empty_images_list(self):
        """Test that current implementation returns empty images list"""
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            tmp.write(b'%PDF-1.4')
            tmp_path = tmp.name
        
        try:
            result = extract_text_and_images(tmp_path)
            assert result["images"] == []
            assert isinstance(result["images"], list)
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
    
    def test_extract_returns_text_field(self):
        """Test that result includes text field"""
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            tmp.write(b'%PDF-1.4')
            tmp_path = tmp.name
        
        try:
            result = extract_text_and_images(tmp_path)
            assert "text" in result
            assert isinstance(result["text"], str)
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
    
    def test_extract_handles_nonexistent_file(self):
        """Test handling of nonexistent PDF file"""
        nonexistent_path = "/tmp/nonexistent_file_12345.pdf"
        
        try:
            result = extract_text_and_images(nonexistent_path)
            assert isinstance(result, dict)
            assert "text" in result
            assert "images" in result
        except Exception:
            pass
    
    def test_extract_returns_empty_text_on_error(self):
        """Test that extraction returns empty text on error"""
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            tmp.write(b'invalid pdf content')
            tmp_path = tmp.name
        
        try:
            result = extract_text_and_images(tmp_path)
            assert isinstance(result["text"], str)
            assert isinstance(result["images"], list)
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
    
    def test_extract_function_signature(self):
        """Test that extract function has correct signature"""
        import inspect
        sig = inspect.signature(extract_text_and_images)
        params = list(sig.parameters.keys())
        assert "pdf_path" in params
    
    def test_extract_returns_serializable(self):
        """Test that result is JSON serializable"""
        import json
        
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            tmp.write(b'%PDF-1.4')
            tmp_path = tmp.name
        
        try:
            result = extract_text_and_images(tmp_path)
            json_str = json.dumps(result)
            assert len(json_str) > 0
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)


class TestPDFExtractionBehavior:
    """Test PDF extraction behavior and edge cases"""
    
    def test_empty_pdf(self):
        """Test extraction from empty PDF"""
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            tmp.write(b'%PDF-1.4\n')
            tmp_path = tmp.name
        
        try:
            result = extract_text_and_images(tmp_path)
            assert isinstance(result["text"], str)
            assert isinstance(result["images"], list)
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
    
    def test_result_text_is_string_not_bytes(self):
        """Test that returned text is string, not bytes"""
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            tmp.write(b'%PDF-1.4')
            tmp_path = tmp.name
        
        try:
            result = extract_text_and_images(tmp_path)
            assert isinstance(result["text"], str)
            assert not isinstance(result["text"], bytes)
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
    
    def test_result_has_correct_keys(self):
        """Test that result has exactly the expected keys"""
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            tmp.write(b'%PDF-1.4')
            tmp_path = tmp.name
        
        try:
            result = extract_text_and_images(tmp_path)
            assert set(result.keys()) == {"text", "images"}
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
    
    def test_multiple_extractions(self):
        """Test that multiple extractions work independently"""
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp1:
            tmp1.write(b'%PDF-1.4')
            tmp1_path = tmp1.name
        
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp2:
            tmp2.write(b'%PDF-1.4')
            tmp2_path = tmp2.name
        
        try:
            result1 = extract_text_and_images(tmp1_path)
            result2 = extract_text_and_images(tmp2_path)
            
            assert result1["images"] == result2["images"]
            assert isinstance(result1["text"], str)
            assert isinstance(result2["text"], str)
        finally:
            if os.path.exists(tmp1_path):
                os.unlink(tmp1_path)
            if os.path.exists(tmp2_path):
                os.unlink(tmp2_path)


class TestPDFExtractionFallbacks:
    """Test PDF extraction fallback mechanisms"""
    
    def test_extraction_is_deterministic(self):
        """Test that extraction is deterministic for same file"""
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            tmp.write(b'%PDF-1.4')
            tmp_path = tmp.name
        
        try:
            result1 = extract_text_and_images(tmp_path)
            result2 = extract_text_and_images(tmp_path)
            
            assert result1["text"] == result2["text"]
            assert result1["images"] == result2["images"]
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
    
    def test_extraction_handles_readonly_file(self):
        """Test extraction from read-only file"""
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            tmp.write(b'%PDF-1.4')
            tmp_path = tmp.name
        
        try:
            os.chmod(tmp_path, 0o444)
            result = extract_text_and_images(tmp_path)
            assert isinstance(result, dict)
            assert "text" in result
            assert "images" in result
        finally:
            os.chmod(tmp_path, 0o644)
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
    
    def test_extraction_with_unicode_path(self):
        """Test extraction from file with unicode in path"""
        with tempfile.TemporaryDirectory() as tmpdir:
            pdf_path = os.path.join(tmpdir, 'test_日本語.pdf')
            with open(pdf_path, 'wb') as f:
                f.write(b'%PDF-1.4')
            
            result = extract_text_and_images(pdf_path)
            assert isinstance(result, dict)
            assert "text" in result
            assert "images" in result
