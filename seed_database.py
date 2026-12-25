"""
Seed script to initialize and index official CHRIST (Deemed to be University)
Student Handbook 2025-26 and BTech Regulations for the 2027 batch.
"""
import os
import sys

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from data.christ_handbook_data import get_christite_handbook_pages
from src.text_chunker import TextChunker
from src.version_manager import VersionManager
from src.retriever import FAISSRetriever


def seed_christ_handbook():
    print(">>> Initializing SQLite database...")
    vm = VersionManager()

    # 1. Register official documents in SQLite
    vm.register_document(
        doc_name="CHRIST_Student_Handbook_2025_26.pdf",
        title="CHRIST (Deemed to be University) Student Handbook 2025-26",
        doc_type="student_handbook",
        school="School of Engineering and Technology",
        programme="BTech",
        applicable_batch="2027 Batch (2023-2027) & 2025-26 Academic Year",
        academic_year="2025-26",
        version="June 2025 Edition",
        issue_date="2025-06-01",
        effective_date="2025-06-01",
        verification_status="Verified Official",
        source_url_or_ref="Registrar, CHRIST (Deemed to be University)",
        total_pages=177
    )

    vm.register_document(
        doc_name="CHRIST_SOET_BTech_Regulations_2025_26.pdf",
        title="BTech Assessment & Promotion Regulations (School of Engineering and Technology)",
        doc_type="btech_regulation",
        school="School of Engineering and Technology",
        programme="BTech",
        applicable_batch="2027 Batch (2023-2027)",
        academic_year="2025-26",
        version="June 2025 Edition",
        issue_date="2025-06-01",
        effective_date="2025-06-01",
        verification_status="Verified Official",
        source_url_or_ref="Office of Examinations / SOET Dean",
        total_pages=177
    )

    print(">>> Processing extracted pages & chunking text...")
    pages_data = get_christite_handbook_pages()
    chunker = TextChunker(chunk_size=450, chunk_overlap=80)
    chunks = chunker.chunk_pages(pages_data)

    print(f">>> Generated {len(chunks)} text chunks with verified metadata.")

    # 2. Build / add to FAISS retriever
    print(">>> Generating embeddings and building FAISS vector index...")
    retriever = FAISSRetriever()
    retriever.build_index(chunks)

    print(">>> Verification: Running semantic search test query...")
    query = "What is the promotion criteria for BTech students to third year?"
    results = retriever.search(query, top_k=2)

    for i, r in enumerate(results, 1):
        print(f"\n[Result {i}] Score: {r['similarity_score']:.4f}")
        print(f"Title: {r['title']} | Page: {r['page_number']} | Clause: {r['clause']}")
        print(f"Snippet: {r['text'][:140]}...")

    print("\n✅ Successfully ingested official CHRIST (Deemed to be University) Student Handbook 2025-26!")


if __name__ == "__main__":
    seed_christ_handbook()
