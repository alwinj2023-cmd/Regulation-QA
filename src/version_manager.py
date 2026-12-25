import os
import sqlite3
from typing import List, Dict, Any, Optional


class VersionManager:
    """
    Manages SQLite database storage tailored for CHRIST (Deemed to be University):
      - School: School of Engineering and Technology (SOET) / Central
      - Applicable Batch: e.g., '2023-2027', '2027 Batch'
      - Academic Year: e.g., '2023-24'
      - Document Type:
          1. Program Regulation (BTech specific)
          2. General Student Handbook
          3. Examination & Assessment Handbook / Rules
          4. Academic Circular / Notification
      - Hierarchy & Precedence Rules:
          - Programme-specific BTech regulations take precedence over general Student Handbook
            unless an official circular overrides it.
      - Status / Verification: 'Verified Official', 'Needs Verification', 'Archived'
    """

    def __init__(self, db_path: str = "database/regulations_metadata.db"):
        self.db_path = db_path
        os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
        self.init_db()

    def get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self):
        """Initializes tables for CHRIST University documents and conflict logs."""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Documents table with CHRIST-specific metadata
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    doc_name TEXT UNIQUE NOT NULL,
                    title TEXT NOT NULL,
                    doc_type TEXT NOT NULL, -- 'btech_regulation', 'student_handbook', 'exam_rules', 'circular'
                    school TEXT DEFAULT 'School of Engineering and Technology',
                    programme TEXT DEFAULT 'BTech',
                    applicable_batch TEXT, -- e.g. '2027 Batch (2023-2027)'
                    academic_year TEXT,    -- e.g. '2023-24'
                    version TEXT,          -- e.g. 'Curriculum 2023', 'Ver 1.0'
                    issue_date TEXT,
                    effective_date TEXT,
                    verification_status TEXT DEFAULT 'Verified Official', -- 'Verified Official', 'Needs Verification'
                    source_url_or_ref TEXT,
                    total_pages INTEGER,
                    content_hash TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            # Safe migration for existing databases missing content_hash
            cursor.execute("PRAGMA table_info(documents)")
            existing_cols = {row[1] for row in cursor.fetchall()}
            if "content_hash" not in existing_cols:
                cursor.execute("ALTER TABLE documents ADD COLUMN content_hash TEXT")

            # Document Chunks metadata
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    doc_name TEXT NOT NULL,
                    page_number INTEGER NOT NULL,
                    clause TEXT,
                    text_preview TEXT,
                    FOREIGN KEY (doc_name) REFERENCES documents(doc_name)
                );
            """)

            # Conflict & Hierarchy Precedence Log
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS conflicts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    primary_doc TEXT NOT NULL,
                    secondary_doc TEXT NOT NULL,
                    clause_reference TEXT,
                    issue_summary TEXT,
                    precedence_applied TEXT,
                    status TEXT DEFAULT 'Flagged for Verification',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            conn.commit()

    def register_document(
        self,
        doc_name: str,
        title: str,
        doc_type: str,
        school: str = "School of Engineering and Technology",
        programme: str = "BTech",
        applicable_batch: Optional[str] = "2027 Batch (2023-2027)",
        academic_year: Optional[str] = "2023-24",
        version: Optional[str] = None,
        issue_date: Optional[str] = None,
        effective_date: Optional[str] = None,
        verification_status: str = "Verified Official",
        source_url_or_ref: Optional[str] = None,
        total_pages: int = 1,
        content_hash: Optional[str] = None
    ) -> int:
        """Registers a CHRIST University document with strict batch and programme metadata."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO documents (
                    doc_name, title, doc_type, school, programme, applicable_batch,
                    academic_year, version, issue_date, effective_date,
                    verification_status, source_url_or_ref, total_pages, content_hash
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(doc_name) DO UPDATE SET
                    title=excluded.title,
                    doc_type=excluded.doc_type,
                    school=excluded.school,
                    programme=excluded.programme,
                    applicable_batch=excluded.applicable_batch,
                    academic_year=excluded.academic_year,
                    version=excluded.version,
                    issue_date=excluded.issue_date,
                    effective_date=excluded.effective_date,
                    verification_status=excluded.verification_status,
                    source_url_or_ref=excluded.source_url_or_ref,
                    total_pages=excluded.total_pages,
                    content_hash=excluded.content_hash;
            """, (
                doc_name, title, doc_type, school, programme, applicable_batch,
                academic_year, version, issue_date, effective_date,
                verification_status, source_url_or_ref, total_pages, content_hash
            ))
            conn.commit()
            return cursor.lastrowid

    def find_by_hash(self, content_hash: str) -> Optional[Dict[str, Any]]:
        """Returns an existing document matching the given SHA-256 content hash, if any."""
        if not content_hash:
            return None
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM documents WHERE content_hash = ? LIMIT 1", (content_hash,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_document(self, doc_name: str) -> Optional[Dict[str, Any]]:
        """Returns an existing document matching doc_name, if any."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM documents WHERE doc_name = ? LIMIT 1", (doc_name,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def list_documents(self) -> List[Dict[str, Any]]:
        """Lists all registered CHRIST documents."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM documents ORDER BY created_at DESC")
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
