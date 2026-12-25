import os
import pytest
from src.document_loader import DocumentLoader
from src.text_chunker import TextChunker
from src.version_manager import VersionManager


def test_text_chunker_basic():
    chunker = TextChunker(chunk_size=100, chunk_overlap=20)
    sample_pages = [
        {
            "doc_name": "sample_regulation.pdf",
            "doc_type": "regulation",
            "page_number": 1,
            "text": "Clause 4.1 Attendance. Every student must maintain minimum 75% attendance to write exams.",
            "version": "R2021",
            "effective_date": "2021-08-01",
            "total_pages": 1
        }
    ]

    chunks = chunker.chunk_pages(sample_pages)
    assert len(chunks) >= 1
    assert chunks[0]["page_number"] == 1
    assert "Clause 4.1" in chunks[0]["clause"]
    assert chunks[0]["doc_name"] == "sample_regulation.pdf"


def test_version_manager(tmp_path):
    test_db = str(tmp_path / "test_reg.db")
    vm = VersionManager(db_path=test_db)
    
    vm.register_document(
        doc_name="BTech_R2021.pdf",
        doc_type="regulation",
        version="R2021",
        effective_date="2021-09-01",
        total_pages=45
    )

    docs = vm.list_documents()
    assert len(docs) == 1
    assert docs[0]["doc_name"] == "BTech_R2021.pdf"
    assert docs[0]["version"] == "R2021"
