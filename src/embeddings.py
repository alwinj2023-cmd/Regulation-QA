import os
from typing import List, Union
import numpy as np

try:
    from sentence_transformers import SentenceTransformer
except ImportError:
    SentenceTransformer = None


class EmbeddingGenerator:
    """
    Generates dense vector embeddings using Sentence Transformers.
    Default model: 'all-MiniLM-L6-v2' (lightweight, fast, 384-dimensional).
    """

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model_name = os.getenv("EMBEDDING_MODEL_NAME", model_name)
        self._model = None

    @property
    def model(self):
        if self._model is None:
            if SentenceTransformer is None:
                raise ImportError(
                    "sentence-transformers is not installed. "
                    "Please install it using: pip install sentence-transformers"
                )
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def generate_embeddings(self, texts: List[str]) -> np.ndarray:
        """
        Embeds a list of text strings into numpy float32 vectors.
        """
        if not texts:
            return np.empty((0, 384), dtype=np.float32)

        embeddings = self.model.encode(
            texts,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True
        )
        return embeddings.astype(np.float32)

    def generate_query_embedding(self, query: str) -> np.ndarray:
        """
        Embeds a single query string.
        """
        emb = self.generate_embeddings([query])
        return emb
