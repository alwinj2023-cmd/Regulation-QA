import os
from typing import List, Dict, Any, Optional
import fitz  # PyMuPDF


class DocumentLoader:
    """
    Extracts text from CHRIST University PDFs using PyMuPDF (fitz)
    while preserving document hierarchy, batch relevance, and 1-indexed page citations.
    """

    SUPPORTED_DOC_TYPES = [
        "btech_regulation",   # School of Engineering & Technology BTech Programme Regulations
        "student_handbook",   # CHRIST University General Student Handbook
        "exam_rules",         # Office of Examinations Assessment & Evaluation Rules
        "circular"            # Registrar / COE Circulars & Notifications
    ]

    def __init__(self):
        pass

    @staticmethod
    def extract_from_bytes(
        file_bytes: bytes,
        doc_name: str,
        title: str,
        doc_type: str = "btech_regulation",
        applicable_batch: str = "2027 Batch (2023-2027)",
        academic_year: str = "2023-24",
        version: Optional[str] = None,
        effective_date: Optional[str] = None,
        verification_status: str = "Verified Official",
        source_ref: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Extracts text from in-memory PDF bytes with CHRIST University metadata attached to every page.
        """
        try:
            doc = fitz.open(stream=file_bytes, filetype="pdf")
            total_pages = len(doc)
            pages_data = []

            for page_idx in range(total_pages):
                page = doc[page_idx]
                text = page.get_text("text").strip()

                pages_data.append({
                    "doc_name": doc_name,
                    "title": title,
                    "doc_type": doc_type,
                    "school": "School of Engineering and Technology",
                    "programme": "BTech",
                    "applicable_batch": applicable_batch,
                    "academic_year": academic_year,
                    "page_number": page_idx + 1,
                    "text": text,
                    "version": version or "N/A",
                    "effective_date": effective_date or "N/A",
                    "verification_status": verification_status,
                    "source_ref": source_ref or "Official CHRIST Document",
                    "total_pages": total_pages
                })

            doc.close()
            return pages_data

        except Exception as e:
            raise RuntimeError(f"Failed to extract text from {doc_name}: {str(e)}") from e
