from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any


class CodeParser:
    LANGUAGES = {
        ".py": "python",
        ".js": "javascript",
        ".ts": "typescript",
        ".tsx": "tsx",
        ".jsx": "jsx",
        ".java": "java",
        ".cpp": "cpp",
        ".c": "c",
        ".h": "c",
        ".hpp": "cpp",
        ".rs": "rust",
        ".go": "go",
        ".rb": "ruby",
        ".php": "php",
        ".swift": "swift",
        ".kt": "kotlin",
        ".scala": "scala",
        ".rs": "rust",
        ".sh": "bash",
        ".bash": "bash",
        ".zsh": "bash",
        ".sql": "sql",
        ".r": "r",
        ".m": "objective-c",
        ".mm": "objective-c",
        ".cs": "c-sharp",
        ".fs": "fsharp",
        ".lua": "lua",
        ".pl": "perl",
        ".pm": "perl",
        ".hs": "haskell",
        ".svelte": "html",
        ".vue": "html",
        ".yaml": "yaml",
        ".yml": "yaml",
        ".json": "json",
        ".xml": "xml",
        ".md": "markdown",
        ".rst": "markdown",
    }

    def __init__(self, min_chunk_lines: int = 3, max_chunk_lines: int = 200) -> None:
        self.min_chunk_lines = min_chunk_lines
        self.max_chunk_lines = max_chunk_lines

    def parse(self, file_path: str, language: str = "") -> list[dict[str, Any]]:
        path = Path(file_path)
        if not language:
            language = self.LANGUAGES.get(path.suffix.lower(), "text")
        source = path.read_text(encoding="utf-8", errors="replace")
        chunks = self._chunk_by_structure(source, language, str(path))
        return chunks

    def _chunk_by_structure(self, source: str, language: str, file_path: str) -> list[dict[str, Any]]:
        lines = source.split("\n")

        if language == "text" or language == "markdown":
            return self._chunk_markdown(source, file_path)

        definitions = self._find_definitions(lines, language)

        if not definitions:
            chunks = self._chunk_by_line_count(source, language, file_path, lines)
            return chunks

        chunks: list[dict[str, Any]] = []
        for i, defn in enumerate(definitions):
            start = defn["start"]
            end = definitions[i + 1]["start"] if i + 1 < len(definitions) else len(lines)
            chunk_lines = lines[start:end]
            if len(chunk_lines) < self.min_chunk_lines:
                continue
            text = "\n".join(chunk_lines)
            chunk_id = hashlib.sha256(text.encode()).hexdigest()[:16]
            chunks.append({
                "chunk_id": f"code_{chunk_id}",
                "text": text,
                "heading_path": defn["name"],
                "page_num": 0,
                "token_count": len(text.split()),
                "source_type": "code",
                "language": language,
                "file_path": file_path,
                "line_start": start + 1,
                "line_end": end,
            })
        return chunks

    def _find_definitions(self, lines: list[str], language: str) -> list[dict[str, Any]]:
        patterns = {
            "python": [
                (r'^\s*(?:async\s+)?def\s+(\w+)\s*\(', "function"),
                (r'^\s*(?:async\s+)?class\s+(\w+)', "class"),
            ],
            "javascript": [
                (r'^\s*(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*\(',
                 "function"),
                (r'^\s*(?:export\s+)?class\s+(\w+)', "class"),
                (r'^\s*(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s+)?\(',
                 "function"),
            ],
            "typescript": [
                (r'^\s*(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*\(',
                 "function"),
                (r'^\s*(?:export\s+)?class\s+(\w+)', "class"),
                (r'^\s*(?:export\s+)?interface\s+(\w+)', "interface"),
                (r'^\s*(?:export\s+)?type\s+(\w+)\s*=', "type"),
            ],
            "java": [
                (r'^\s*(?:public|private|protected|static|\s)*\s+(?:class|interface)\s+(\w+)',
                 "class"),
                (r'^\s*(?:public|private|protected|static|\s)*\s+\w+\s+(\w+)\s*\([^)]*\)\s*(?:throws\s+\w+)?\s*\{',
                 "method"),
            ],
            "cpp": [
                (r'^\s*(?:class|struct)\s+(\w+)', "class"),
                (r'^\s*\w+(?:\s*\*)?\s+(\w+)\s*\(', "function"),
            ],
        }

        compiled = []
        for pattern, kind in patterns.get(language, []):
            compiled.append((re.compile(pattern), kind))

        definitions: list[dict[str, Any]] = []
        for i, line in enumerate(lines):
            for pattern, kind in compiled:
                m = pattern.search(line)
                if m:
                    definitions.append({
                        "name": m.group(1),
                        "kind": kind,
                        "start": i,
                        "line": line.strip(),
                    })
                    break
        return definitions

    def _chunk_by_line_count(self, source: str, language: str, file_path: str, lines: list[str]) -> list[dict[str, Any]]:
        chunks: list[dict[str, Any]] = []
        for i in range(0, len(lines), self.max_chunk_lines):
            chunk_lines = lines[i:i + self.max_chunk_lines]
            text = "\n".join(chunk_lines)
            if len(text.strip()) < 10:
                continue
            chunk_id = hashlib.sha256(text.encode()).hexdigest()[:16]
            chunks.append({
                "chunk_id": f"code_{chunk_id}",
                "text": text,
                "heading_path": f"lines_{i + 1}-{i + len(chunk_lines)}",
                "page_num": 0,
                "token_count": len(text.split()),
                "source_type": "code",
                "language": language,
                "file_path": file_path,
                "line_start": i + 1,
                "line_end": i + len(chunk_lines),
            })
        return chunks

    def _chunk_markdown(self, source: str, file_path: str) -> list[dict[str, Any]]:
        chunks: list[dict[str, Any]] = []
        lines = source.split("\n")
        current_path: list[str] = []
        current_chunk: list[str] = []

        heading_re = re.compile(r'^(#{1,6})\s+(.+)$')

        def flush():
            nonlocal current_chunk
            if current_chunk:
                text = "\n".join(current_chunk).strip()
                if text:
                    chunk_id = hashlib.sha256(text.encode()).hexdigest()[:16]
                    chunks.append({
                        "chunk_id": f"code_{chunk_id}",
                        "text": text,
                        "heading_path": " > ".join(current_path) if current_path else "",
                        "page_num": 0,
                        "token_count": len(text.split()),
                        "source_type": "text",
                        "language": "markdown",
                        "file_path": file_path,
                    })
                current_chunk = []

        for line in lines:
            m = heading_re.match(line)
            if m:
                flush()
                level = len(m.group(1))
                heading_text = m.group(2)
                current_path = current_path[:level - 1] + [heading_text]
                current_chunk.append(line)
            else:
                current_chunk.append(line)
        flush()
        return chunks
