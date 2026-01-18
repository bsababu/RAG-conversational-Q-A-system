"""Minimal PDF preprocessing utilities.

Provides a conservative, dependency-tolerant extractor that returns text and an
empty images list when image extraction dependencies are not available. This
module is intentionally simple and non-hallucinating: it extracts raw text and
returns it for downstream embedding.
"""
from typing import Dict, List
import logging

logger = logging.getLogger(__name__)


def extract_text_and_images(pdf_path: str) -> Dict[str, object]:
    """Extract text (and images when possible) from a PDF file.

    Returns:
      {"text": <str>, "images": [<bytes>, ...]} -- images list may be empty.
    """
    text = ""
    images: List[bytes] = []

    # Try pdfplumber first (better text extraction), fall back to PyPDF2
    try:
        import pdfplumber
        with pdfplumber.open(pdf_path) as pdf:
            pages = []
            for p in pdf.pages:
                pages.append(p.extract_text() or "")
            text = "\n\n".join(pages)
        logger.info(f"Extracted text from PDF with pdfplumber: {len(text)} chars")
        return {"text": text, "images": images}
    except Exception:
        pass

    try:
        # pypdf is installed as `pypdf` in requirements; use it as a fallback
        from pypdf import PdfReader
        reader = PdfReader(pdf_path)
        pages = []
        for p in reader.pages:
            try:
                pages.append(p.extract_text() or "")
            except Exception:
                pages.append("")
        text = "\n\n".join(pages)
        logger.info(f"Extracted text from PDF with pypdf: {len(text)} chars")
    except Exception as e:
        logger.error(f"Failed to extract PDF text with pypdf: {e}")

    return {"text": text, "images": images}
