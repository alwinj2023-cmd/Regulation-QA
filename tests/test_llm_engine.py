import os
import pytest
from src.llm_engine import LLMEngine


def test_llm_key_validation_placeholder():
    # Placeholder key should be detected as invalid
    engine = LLMEngine(api_key="your_gemini_api_key_here")
    assert engine.is_key_syntactically_valid() is False

    test_res = engine.test_connection()
    assert test_res["success"] is False
    assert "placeholder" in test_res["message"]


def test_llm_key_validation_empty():
    engine = LLMEngine(api_key="")
    assert engine.is_key_syntactically_valid() is False

    test_res = engine.test_connection()
    assert test_res["success"] is False
    assert "empty" in test_res["message"]


def test_llm_fallback_answering_without_crash():
    # Should not throw 400 error when key is placeholder or invalid
    engine = LLMEngine(api_key="your_gemini_api_key_here")
    dummy_chunks = [
        {
            "doc_name": "CHRIST_Student_Handbook_2025_26.pdf",
            "title": "CHRIST Student Handbook 2025-26",
            "doc_type": "student_handbook",
            "page_number": 95,
            "clause": "End Semester Examinations (ESE)",
            "text": "A student must have at least 85% of attendance in aggregate at the end of the semester.",
            "applicable_batch": "2027 Batch"
        }
    ]
    res = engine.generate_answer(
        query="What is the attendance required?",
        context_chunks=dummy_chunks
    )
    assert res["status"] == "FALLBACK_KEY_MISSING"
    assert "85%" in res["answer"]
    assert len(res["citations"]) == 1
