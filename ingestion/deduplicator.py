from __future__ import annotations

import hashlib
from typing import Any

from datasketch import MinHash, MinHashLSH


class Deduplicator:
    def __init__(self, threshold: float = 0.85, num_perm: int = 128) -> None:
        self.threshold = threshold
        self.num_perm = num_perm
        self.lsh = MinHashLSH(threshold=threshold, num_perm=num_perm)
        self._chunk_map: dict[str, dict[str, Any]] = {}

    def _shingles(self, text: str, k: int = 5) -> set[str]:
        words = text.lower().split()
        if len(words) < k:
            return set(words)
        return {" ".join(words[i:i + k]) for i in range(len(words) - k + 1)}

    def _minhash(self, text: str) -> MinHash:
        m = MinHash(num_perm=self.num_perm)
        for shingle in self._shingles(text):
            m.update(shingle.encode("utf-8"))
        return m

    def is_duplicate(self, chunk: dict[str, Any]) -> tuple[bool, str | None]:
        key = chunk.get("chunk_id", "")
        text = chunk.get("text", "")
        m = self._minhash(text)
        results = self.lsh.query(m)
        if results:
            return True, results[0]
        self.lsh.insert(key, m)
        self._chunk_map[key] = chunk
        return False, None

    def deduplicate(self, chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
        unique: list[dict[str, Any]] = []
        for chunk in chunks:
            dup, existing_id = self.is_duplicate(chunk)
            if not dup:
                unique.append(chunk)
        return unique

    def clear(self) -> None:
        self.lsh = MinHashLSH(threshold=self.threshold, num_perm=self.num_perm)
        self._chunk_map.clear()
