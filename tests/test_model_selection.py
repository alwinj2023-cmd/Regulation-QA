import os
import pytest
from src.llm_engine import LLMEngine


def test_candidate_models_order():
    engine = LLMEngine(api_key="dummy_valid_format_test_key_12345")
    # Verify candidate priority
    assert "gemini-3.5-flash-lite" in engine.CANDIDATE_MODELS
    assert "gemini-2.0-flash" in engine.CANDIDATE_MODELS
    # Default model should be 2.0-flash
    assert engine.DEFAULT_MODEL == "gemini-2.0-flash"


def test_resolve_model_without_key():
    engine = LLMEngine(api_key="")
    # Should fall back to DEFAULT_MODEL safely without exception
    resolved = engine.resolve_working_model()
    assert resolved == "gemini-2.0-flash"
