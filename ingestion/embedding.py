from __future__ import annotations

from typing import Any

from core.config import settings


class DenseEmbedder:
    """bge-m3 dense embeddings."""

    def __init__(self, model_name: str = "") -> None:
        self.model_name = model_name or settings.hf_embedding_model
        self._model: SentenceTransformer | None = None

    def _load(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def embed(self, texts: list[str]) -> list[list[float]]:
        model = self._load()
        embeddings = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return [e.tolist() for e in embeddings]

    def embed_query(self, query: str) -> list[float]:
        return self.embed([query])[0]

    @property
    def dimension(self) -> int:
        model = self._load()
        return model.get_sentence_embedding_dimension()


class BM25Index:
    """Simple in-memory BM25 (Okapi) index."""
    """Simple in-memory BM25 (Okapi) index."""
    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self._docs: list[dict[str, Any]] = []
        self._doc_freqs: list[dict[str, int]] = []
        self._idf: dict[str, float] = {}
        self._avgdl: float = 0.0
        self._built = False

    def add_documents(self, docs: list[dict[str, Any]]) -> None:
        self._docs = docs
        self._build()

    def _build(self) -> None:
        N = len(self._docs)
        if N == 0:
            return

        term_doc_count: dict[str, int] = {}
        total_terms = 0
        self._doc_freqs = []

        for doc in self._docs:
            text = doc.get("text", "")
            terms = text.lower().split()
            freq: dict[str, int] = {}
            for t in terms:
                freq[t] = freq.get(t, 0) + 1
            self._doc_freqs.append(freq)
            total_terms += len(terms)
            for t in set(terms):
                term_doc_count[t] = term_doc_count.get(t, 0) + 1

        self._avgdl = total_terms / N if N > 0 else 0.0
        import numpy as np
        self._idf = {}
        for term, df in term_doc_count.items():
            self._idf[term] = float(np.log(1 + (N - df + 0.5) / (df + 0.5)))

        self._built = True

    def search(self, query: str, top_k: int = 50) -> list[dict[str, Any]]:
        if not self._built or not self._docs:
            return []

        query_terms = query.lower().split()
        scores: list[float] = []

        for i, freq in enumerate(self._doc_freqs):
            score = 0.0
            doc_len = sum(freq.values())
            for term in query_terms:
                if term in self._idf and term in freq:
                    tf = freq[term]
                    score += self._idf[term] * (tf * (self.k1 + 1)) / (
                        tf + self.k1 * (1 - self.b + self.b * doc_len / self._avgdl)
                    )
            scores.append(score)

        ranked = sorted(
            [(s, i) for i, s in enumerate(scores) if s > 0],
            key=lambda x: -x[0],
        )[:top_k]

        results: list[dict[str, Any]] = []
        for score, idx in ranked:
            chunk = dict(self._docs[idx])
            chunk["bm25_score"] = float(score)
            chunk["retrieval_score"] = float(score)
            results.append(chunk)
        return results


dense_embedder = DenseEmbedder()
