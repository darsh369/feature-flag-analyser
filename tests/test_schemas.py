import pytest
from pydantic import ValidationError

from schemas import MAX_DOCUMENT_CHARS, AnalysisRequest


def test_rejects_blank_or_tiny_documents():
    for bad in ["", "   ", "x" * 5, " " * 30 + "short"]:
        with pytest.raises(ValidationError):
            AnalysisRequest(document_content=bad)


def test_rejects_documents_over_the_limit():
    with pytest.raises(ValidationError):
        AnalysisRequest(document_content="x" * (MAX_DOCUMENT_CHARS + 1))


def test_strips_whitespace():
    req = AnalysisRequest(document_content="   Feature Flag: NEW_CHECKOUT_FLOW enabled   ")
    assert req.document_content == "Feature Flag: NEW_CHECKOUT_FLOW enabled"
