from __future__ import annotations

import hashlib
import re
from typing import Any


class TextParser:
    def __init__(
        self,
        chunk_size: int = 500,
        chunk_overlap: int = 50,
        semantic_threshold: float = 0.5,
        model_name: str = "BAAI/bge-m3",
    ) -> None:
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.semantic_threshold = semantic_threshold
        self._model: SentenceTransformer | None = None
        self._model_name = model_name

    def _get_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self._model_name)
        return self._model

    def parse(self, file_path: str) -> list[dict[str, Any]]:
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            text = f.read()
        return self._chunk(text, source=file_path)

    def _chunk(self, text: str, source: str = "") -> list[dict[str, Any]]:
        if len(text.split()) < self.chunk_size:
            chunk_id = hashlib.sha256(text.encode()).hexdigest()[:16]
            return [{
                "chunk_id": f"text_{chunk_id}",
                "text": text.strip(),
                "heading_path": "",
                "page_num": 0,
                "token_count": len(text.split()),
                "source_type": "text",
                "content_hash": chunk_id,
            }]

        paragraphs = re.split(r'\n\s*\n', text)
        paragraphs = [p.strip() for p in paragraphs if p.strip()]

        merge_chunks = self._recursive_merge(paragraphs)
        semantic_chunks = self._semantic_split(merge_chunks)

        result = []
        for chunk_text in semantic_chunks:
            if not chunk_text.strip():
                continue
            chunk_id = hashlib.sha256(chunk_text.encode()).hexdigest()[:16]
            result.append({
                "chunk_id": f"text_{chunk_id}",
                "text": chunk_text.strip(),
                "heading_path": "",
                "page_num": 0,
                "token_count": len(chunk_text.split()),
                "source_type": "text",
                "content_hash": chunk_id,
            })
        return result

    def _recursive_merge(self, paragraphs: list[str]) -> list[str]:
        merged: list[str] = []
        current = ""

        for para in paragraphs:
            candidate = (current + "\n\n" + para).strip() if current else para
            if len(candidate.split()) <= self.chunk_size:
                current = candidate
            else:
                if current:
                    merged.append(current)
                current = para

        if current:
            merged.append(current)
        return merged

    def _semantic_split(self, chunks: list[str]) -> list[str]:
        if len(chunks) <= 1:
            return chunks

        try:
            import numpy as np
            model = self._get_model()
            embeddings = model.encode(chunks, normalize_embeddings=True)
        except ImportError:
            return chunks
        except Exception:
            return chunks

        final: list[str] = []
        current = chunks[0]

        for i in range(1, len(chunks)):
            sim = float(np.dot(embeddings[i - 1], embeddings[i]))
            candidate = current + "\n\n" + chunks[i]
            if sim >= self.semantic_threshold and len(candidate.split()) <= self.chunk_size * 2:
                current = candidate
            else:
                final.append(current)
                current = chunks[i]

        if current:
            final.append(current)
        return final
