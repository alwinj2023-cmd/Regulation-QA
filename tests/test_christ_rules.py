import pytest
from src.text_chunker import TextChunker
from src.version_manager import VersionManager
from src.conflict_detector import ConflictDetector


def test_christ_chunker_metadata():
    chunker = TextChunker(chunk_size=150, chunk_overlap=30)
    pages = [
        {
            "doc_name": "CHRIST_BTech_Curriculum_2023_27.pdf",
            "title": "BTech Academic Regulations 2023-27 (SOET)",
            "doc_type": "btech_regulation",
            "school": "School of Engineering and Technology",
            "programme": "BTech",
            "applicable_batch": "2027 Batch (2023-2027)",
            "academic_year": "2023-24",
            "page_number": 12,
            "text": "Clause 6.2 Attendance Criteria. A student of BTech must maintain an aggregate attendance of at least 85% in each course.",
            "version": "R2023",
            "effective_date": "2023-07-15",
            "verification_status": "Verified Official",
            "source_ref": "CHRIST University Academic Council"
        }
    ]

    chunks = chunker.chunk_pages(pages)
    assert len(chunks) >= 1
    c = chunks[0]
    assert c["title"] == "BTech Academic Regulations 2023-27 (SOET)"
    assert c["applicable_batch"] == "2027 Batch (2023-2027)"
    assert c["page_number"] == 12
    assert "Clause 6.2" in c["clause"]


def test_conflict_detector_hierarchy():
    detector = ConflictDetector()
    chunks = [
        {"doc_type": "student_handbook", "applicable_batch": "2027 Batch"},
        {"doc_type": "btech_regulation", "applicable_batch": "2027 Batch"}
    ]
    notices = detector.check_for_conflicts(chunks, target_batch="2027")
    types = [n["type"] for n in notices]
    assert "Document Hierarchy Applied" in types


def test_conflict_detector_batch_mismatch():
    detector = ConflictDetector()
    chunks = [
        {"doc_type": "btech_regulation", "applicable_batch": "2025 Batch"}
    ]
    notices = detector.check_for_conflicts(chunks, target_batch="2027")
    types = [n["type"] for n in notices]
    assert "Batch Applicability Notice" in types
