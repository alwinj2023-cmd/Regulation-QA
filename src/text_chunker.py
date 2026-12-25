import re
from typing import List, Dict, Any


class TextChunker:
    """
    Splits CHRIST University document pages into chunks while preserving:
      - doc_name & official title
      - doc_type (BTech Regulation, Student Handbook, Exam Rules, Circular)
      - page_number & total_pages
      - applicable_batch (e.g. 2027 Batch)
      - academic_year (e.g. 2023-24)
      - clause / section header
    """

    def __init__(self, chunk_size: int = 500, chunk_overlap: int = 100):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    @staticmethod
    def detect_clause(text: str) -> str:
        """
        Detects clauses, sections, and policy rules in CHRIST University handbooks & regulations.
        """
        match = re.search(
            r'(?:Clause|Section|Rule|Article|Regulation|Policy)\s+([0-9]+(?:\.[0-9]+)*)',
            text,
            re.IGNORECASE
        )
        if match:
            return match.group(0)
        return "General Clause"

    def chunk_pages(self, pages_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        chunks = []
        global_chunk_id = 0

        for page in pages_data:
            text = page.get("text", "").strip()
            if not text:
                continue

            start = 0
            text_len = len(text)

            while start < text_len:
                end = min(start + self.chunk_size, text_len)
                
                if end < text_len:
                    break_point = text.rfind("\n", start, end)
                    if break_point == -1 or break_point <= start:
                        break_point = text.rfind(". ", start, end)
                    if break_point != -1 and break_point > start:
                        end = break_point + 1

                chunk_content = text[start:end].strip()
                if chunk_content:
                    clause = self.detect_clause(chunk_content)
                    chunks.append({
                        "chunk_id": global_chunk_id,
                        "doc_name": page.get("doc_name"),
                        "title": page.get("title"),
                        "doc_type": page.get("doc_type"),
                        "school": page.get("school", "School of Engineering and Technology"),
                        "programme": page.get("programme", "BTech"),
                        "applicable_batch": page.get("applicable_batch", "2027 Batch"),
                        "academic_year": page.get("academic_year", "2023-24"),
                        "page_number": page.get("page_number", 1),
                        "clause": clause,
                        "version": page.get("version"),
                        "effective_date": page.get("effective_date"),
                        "verification_status": page.get("verification_status"),
                        "source_ref": page.get("source_ref"),
                        "text": chunk_content
                    })
                    global_chunk_id += 1

                if end >= text_len:
                    break
                start = max(end - self.chunk_overlap, start + 1)

        return chunks
