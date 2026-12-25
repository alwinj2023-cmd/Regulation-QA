import os
import json
import threading
from typing import List, Dict, Any, Tuple
import numpy as np

try:
    import faiss
except ImportError:
    faiss = None

from src.embeddings import EmbeddingGenerator


class FAISSRetriever:
    """
    Builds, persists, and performs cosine-similarity search over academic regulation chunks
    using FAISS (IndexFlatIP with normalized vectors = cosine similarity).
    Thread-safe for concurrent searches and serialized index updates.
    """

    def __init__(
        self,
        index_dir: str = "faiss_index",
        embedding_generator: EmbeddingGenerator = None
    ):
        self.index_dir = index_dir
        self.index_path = os.path.join(index_dir, "regulations.index")
        self.meta_path = os.path.join(index_dir, "chunks_metadata.json")
        self.embedding_gen = embedding_generator or EmbeddingGenerator()
        self.index = None
        self.metadata: List[Dict[str, Any]] = []
        self._lock = threading.Lock()

        self.load_index()

    def build_index(self, chunks: List[Dict[str, Any]]):
        """
        Embeds chunks and creates a FAISS index atomically.
        """
        if faiss is None:
            raise ImportError("faiss is not installed. Run: pip install faiss-cpu")

        if not chunks:
            return

        texts = [chunk["text"] for chunk in chunks]
        embeddings = self.embedding_gen.generate_embeddings(texts)

        dim = embeddings.shape[1]
        # Inner Product with normalized embeddings corresponds to Cosine Similarity
        new_index = faiss.IndexFlatIP(dim)
        new_index.add(embeddings)

        with self._lock:
            old_index, old_metadata = self.index, self.metadata
            try:
                self.index = new_index
                self.metadata = list(chunks)
                self._save_index_unlocked()
            except Exception:
                self.index, self.metadata = old_index, old_metadata
                raise

    def add_chunks(self, new_chunks: List[Dict[str, Any]]):
        """
        Incrementally adds chunks to the existing index without re-embedding existing documents.
        Embeddings are computed before acquiring the write lock so read searches stay fast.
        """
        if faiss is None:
            raise ImportError("faiss is not installed. Run: pip install faiss-cpu")

        if not new_chunks:
            return

        texts = [chunk["text"] for chunk in new_chunks]
        embeddings = self.embedding_gen.generate_embeddings(texts)

        with self._lock:
            prev_len = len(self.metadata)
            prev_ntotal = self.index.ntotal if self.index is not None else 0
            try:
                if self.index is None:
                    dim = embeddings.shape[1]
                    self.index = faiss.IndexFlatIP(dim)

                self.index.add(embeddings)
                self.metadata.extend(new_chunks)
                self._save_index_unlocked()
            except Exception:
                # Roll back metadata and index if persistence fails
                self.metadata = self.metadata[:prev_len]
                if self.index is not None and self.index.ntotal != prev_ntotal:
                    self.load_index_unlocked()
                raise

    def _save_index_unlocked(self):
        """Saves FAISS index and metadata atomically (caller must hold self._lock)."""
        if faiss is None or self.index is None:
            return
        os.makedirs(self.index_dir, exist_ok=True)
        tmp_index_path = self.index_path + ".tmp"
        tmp_meta_path = self.meta_path + ".tmp"

        faiss.write_index(self.index, tmp_index_path)
        with open(tmp_meta_path, "w", encoding="utf-8") as f:
            json.dump(self.metadata, f, indent=2, ensure_ascii=False)

        os.replace(tmp_index_path, self.index_path)
        os.replace(tmp_meta_path, self.meta_path)

    def save_index(self):
        """Saves FAISS index and metadata to disk safely."""
        with self._lock:
            self._save_index_unlocked()

    def load_index_unlocked(self) -> bool:
        """Loads FAISS index and metadata from disk (caller must hold self._lock)."""
        if faiss is None:
            return False
        if os.path.exists(self.index_path) and os.path.exists(self.meta_path):
            self.index = faiss.read_index(self.index_path)
            with open(self.meta_path, "r", encoding="utf-8") as f:
                self.metadata = json.load(f)
            return True
        return False

    def load_index(self) -> bool:
        """Loads FAISS index and metadata from disk if available."""
        with self._lock:
            return self.load_index_unlocked()

    def replace_document_chunks(self, doc_name: str, new_chunks: List[Dict[str, Any]]):
        """
        Replaces all existing chunks belonging to `doc_name` with `new_chunks`,
        preserving all other documents' chunks in the index.
        Rolls back safely if persistence fails.
        """
        if faiss is None:
            raise ImportError("faiss is not installed. Run: pip install faiss-cpu")

        with self._lock:
            kept_chunks = [c for c in self.metadata if c.get("doc_name") != doc_name]
            combined_chunks = kept_chunks + list(new_chunks)
            old_index, old_metadata = self.index, self.metadata

        if not combined_chunks:
            with self._lock:
                self.index = None
                self.metadata = []
            return

        texts = [chunk["text"] for chunk in combined_chunks]
        embeddings = self.embedding_gen.generate_embeddings(texts)
        dim = embeddings.shape[1]
        new_index = faiss.IndexFlatIP(dim)
        new_index.add(embeddings)

        with self._lock:
            try:
                self.index = new_index
                self.metadata = combined_chunks
                self._save_index_unlocked()
            except Exception:
                self.index, self.metadata = old_index, old_metadata
                raise

    def get_chunks_for_document(self, doc_name: str) -> List[Dict[str, Any]]:
        """Returns a thread-safe copy of all indexed chunks for a specific document."""
        with self._lock:
            return [dict(c) for c in self.metadata if c.get("doc_name") == doc_name]

    @staticmethod
    def evaluate_evidence(chunks: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Produces a qualitative evidence status (NOT a calibrated probability)
        based on retrieval relevance and amount of supporting evidence.
        """
        if not chunks:
            return {
                "level": "Insufficiently Supported",
                "color": "#EF4444",
                "summary": "No regulation excerpts met the similarity threshold."
            }
        scores = [float(c.get("similarity_score", 0.0)) for c in chunks]
        top_score = max(scores)
        avg_score = sum(scores) / len(scores)
        if top_score >= 0.50 and len(chunks) >= 2:
            return {
                "level": "Sufficiently Supported",
                "color": "#10B981",
                "summary": f"{len(chunks)} relevant excerpts (top score: {top_score:.2f}, avg: {avg_score:.2f})."
            }
        if top_score >= 0.30:
            return {
                "level": "Partially Supported",
                "color": "#F59E0B",
                "summary": f"{len(chunks)} excerpt(s) matched moderately (top score: {top_score:.2f})."
            }
        return {
            "level": "Insufficiently Supported",
            "color": "#EF4444",
            "summary": f"Weak match only (top score: {top_score:.2f}). Verify with official documents."
        }

    def search(self, query: str, top_k: int = 4, min_score: float = 0.0) -> List[Dict[str, Any]]:
        """
        Performs semantic search and returns top_k matching chunks with similarity scores
        meeting or exceeding `min_score`.
        Embedding generation runs outside the lock for minimal contention.
        """
        query_emb = self.embedding_gen.generate_query_embedding(query)

        with self._lock:
            if self.index is None or len(self.metadata) == 0:
                return []

            k = min(top_k, self.index.ntotal)
            scores, indices = self.index.search(query_emb, k)

            results = []
            for score, idx in zip(scores[0], indices[0]):
                if idx != -1 and idx < len(self.metadata) and float(score) >= min_score:
                    res = dict(self.metadata[idx])
                    res["similarity_score"] = float(score)
                    results.append(res)

            return results
