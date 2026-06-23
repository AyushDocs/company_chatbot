from __future__ import annotations

import hashlib
import re
from typing import Any

from docx import Document
from docx.oxml.ns import qn


class DOCXParser:
    STYLE_LEVEL_MAP = {
        "Heading 1": 1,
        "Heading 2": 2,
        "Heading 3": 3,
        "Heading 4": 4,
        "Heading 5": 5,
        "Heading 6": 6,
        "Title": 1,
        "Subtitle": 3,
    }

    def __init__(self, min_chunk_tokens: int = 50, max_chunk_tokens: int = 1500) -> None:
        self.min_chunk_tokens = min_chunk_tokens
        self.max_chunk_tokens = max_chunk_tokens

    def parse(self, file_path: str) -> list[dict[str, Any]]:
        doc = Document(file_path)
        elements = self._extract_elements(doc)
        chunks = self._chunk_by_headings(elements)
        return chunks

    def _extract_elements(self, doc: Document) -> list[dict[str, Any]]:
        elements: list[dict[str, Any]] = []
        for para in doc.paragraphs:
            text = para.text.strip()
            if not text:
                continue
            style_name = para.style.name if para.style else ""
            level = self._get_heading_level(para, style_name)
            is_heading = level > 0
            elements.append({
                "type": "heading" if is_heading else "text",
                "text": text,
                "level": level if is_heading else 0,
                "style": style_name,
            })
        for table in doc.tables:
            rows = []
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                rows.append(cells)
            if rows:
                table_text = self._format_table_as_markdown(rows)
                if table_text.strip():
                    elements.append({
                        "type": "table",
                        "text": table_text,
                        "level": 0,
                        "style": "Table",
                    })
        return elements

    def _get_heading_level(self, para, style_name: str) -> int:
        if style_name in self.STYLE_LEVEL_MAP:
            return self.STYLE_LEVEL_MAP[style_name]
        outline_level = para.paragraph_format.outline_level
        if outline_level is not None:
            return outline_level + 1
        pPr = para._p.find(qn("w:pPr"))
        if pPr is not None:
            numPr = pPr.find(qn("w:numPr"))
            if numPr is not None:
                ilvl = numPr.find(qn("w:ilvl"))
                if ilvl is not None:
                    val = ilvl.get(qn("w:val"))
                    if val is not None:
                        level = int(val) + 1
                        if level <= 6:
                            return level
        heading_match = re.match(r'^(CHAPTER|SECTION|PART|ARTICLE)\s+\d+', text := getattr(para, 'text', ''), re.IGNORECASE)
        if heading_match:
            return 1
        return 0

    def _format_table_as_markdown(self, rows: list[list[str]]) -> str:
        lines = []
        for i, row in enumerate(rows):
            lines.append("| " + " | ".join(row) + " |")
            if i == 0:
                lines.append("| " + " | ".join("---" for _ in row) + " |")
        return "\n".join(lines)

    def _chunk_by_headings(self, elements: list[dict[str, Any]]) -> list[dict[str, Any]]:
        chunks: list[dict[str, Any]] = []
        current_path: list[str] = []
        current_chunk: list[str] = []
        current_level = 0

        def flush_chunk():
            if current_chunk:
                text = "\n\n".join(current_chunk).strip()
                if text and len(text.split()) >= 3:
                    chunk_id = hashlib.sha256(text.encode()).hexdigest()[:16]
                    chunks.append({
                        "chunk_id": f"docx_{chunk_id}",
                        "text": text,
                        "heading_path": " > ".join(current_path) if current_path else "",
                        "page_num": 0,
                        "token_count": len(text.split()),
                        "source_type": "text",
                    })

        for elem in elements:
            if elem["type"] == "heading":
                flush_chunk()
                level = elem["level"]
                if level <= len(current_path):
                    current_path = current_path[:level - 1]
                current_path.append(elem["text"])
                current_level = level
                current_chunk = []
            elif elem["type"] == "table":
                if current_chunk:
                    flush_chunk()
                current_chunk.append(elem["text"])
                flush_chunk()
                current_chunk = []
            else:
                current_chunk.append(elem["text"])

        flush_chunk()
        return chunks
