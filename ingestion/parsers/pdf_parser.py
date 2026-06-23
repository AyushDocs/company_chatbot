from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any

import fitz


@dataclass
class TextBlock:
    text: str
    font_size: float
    is_bold: bool
    is_italic: bool
    bbox: tuple[float, float, float, float]
    page_num: int
    block_type: int = 0  # 0=text, 1=image


@dataclass
class Heading:
    level: int
    text: str
    page_num: int
    blocks: list[TextBlock] = field(default_factory=list)
    children: list[Heading] = field(default_factory=list)


class PDFParser:
    MIN_FONT_SIZE = 4.0
    HEADING_SIZE_RATIO = 1.15

    def __init__(self, min_chunk_tokens: int = 50, max_chunk_tokens: int = 1500) -> None:
        self.min_chunk_tokens = min_chunk_tokens
        self.max_chunk_tokens = max_chunk_tokens

    def parse(self, file_path: str) -> list[dict[str, Any]]:
        doc = fitz.open(file_path)
        blocks = self._extract_blocks(doc)
        headings = self._build_heading_tree(blocks)
        chunks = self._chunk_by_headings(blocks, headings)
        doc.close()
        return chunks

    def _extract_blocks(self, doc: fitz.Document) -> list[TextBlock]:
        blocks: list[TextBlock] = []
        for page_num, page in enumerate(doc):
            page_dict = page.get_text("dict")
            for block in page_dict.get("blocks", []):
                if block.get("type") != 0:
                    continue
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        text = span.get("text", "").strip()
                        if not text or len(text) < 2:
                            continue
                        font_size = span.get("size", 12)
                        flags = span.get("flags", 0)
                        blocks.append(TextBlock(
                            text=text,
                            font_size=font_size,
                            is_bold=bool(flags & 2),
                            is_italic=bool(flags & 1),
                            bbox=tuple(span.get("bbox", (0, 0, 0, 0))),
                            page_num=page_num,
                        ))
        return blocks

    def _is_heading(self, block: TextBlock, avg_font_size: float, mode_font_size: float) -> tuple[bool, int]:
        size_ratio = block.font_size / max(avg_font_size, 1.0)
        if size_ratio >= self.HEADING_SIZE_RATIO or block.is_bold:
            if size_ratio >= 1.5:
                return True, 1
            if size_ratio >= 1.3 or block.is_bold:
                return True, 2
            return True, 3
        heading_pattern = re.match(
            r'^(CHAPTER|SECTION|APPENDIX|TABLE\s+OF\s+CONTENTS|LIST\s+OF|'
            r'PART|TITLE|ARTICLE|(\d+\.?)+(\s+|\s*$)|[IVXLCDM]+\.)', block.text, re.IGNORECASE
        )
        if heading_pattern:
            return True, 1 if block.is_bold else 2
        return False, 0

    def _build_heading_tree(self, blocks: list[TextBlock]) -> list[Heading]:
        if not blocks:
            return []

        font_sizes = [b.font_size for b in blocks if b.font_size >= self.MIN_FONT_SIZE]
        if not font_sizes:
            return []

        avg_font_size = sum(font_sizes) / len(font_sizes)
        from collections import Counter
        size_counts = Counter(round(s * 10) / 10 for s in font_sizes)
        mode_font_size = size_counts.most_common(1)[0][0]

        headings: list[Heading] = []
        current: list[Heading] = []

        for block in blocks:
            is_heading, level = self._is_heading(block, avg_font_size, mode_font_size)
            if is_heading:
                h = Heading(level=level, text=block.text, page_num=block.page_num)
                headings.append(h)
                current = [h]
            elif current:
                current[-1].blocks.append(block)

        if not headings:
            return []

        roots: list[Heading] = []
        stack: list[Heading] = []
        for h in headings:
            while stack and stack[-1].level >= h.level:
                stack.pop()
            if stack:
                stack[-1].children.append(h)
            else:
                roots.append(h)
            stack.append(h)

        return roots or [Heading(level=0, text="Document Root", blocks=blocks, children=headings)]

    def _count_tokens(self, text: str) -> int:
        return len(text.split())

    def _merge_blocks(self, blocks: list[TextBlock]) -> str:
        return " ".join(b.text for b in blocks)

    def _chunk_by_headings(self, blocks: list[TextBlock], headings: list[Heading]) -> list[dict[str, Any]]:
        chunks: list[dict[str, Any]] = []
        self._traverse_chunk(headings, [], chunks)
        if not chunks and blocks:
            text = self._merge_blocks(blocks)
            token_count = self._count_tokens(text)
            if token_count >= self.min_chunk_tokens or True:
                chunks.append(self._make_chunk(text, blocks[0].page_num, [], token_count))
        return chunks

    def _traverse_chunk(self, headings: list[Heading], path: list[str], chunks: list[dict[str, Any]]) -> None:
        for heading in headings:
            current_path = path + [heading.text]
            all_blocks: list[TextBlock] = []
            for h in [heading] + self._collect_descendant_blocks(heading):
                all_blocks.extend(h.blocks)

            if all_blocks:
                text = self._merge_blocks(all_blocks)
                token_count = self._count_tokens(text)
                if token_count > 0:
                    chunks.append(self._make_chunk(
                        text=text,
                        page_num=heading.page_num,
                        heading_path=current_path,
                        token_count=token_count,
                    ))

            if heading.children:
                self._traverse_chunk(heading.children, current_path, chunks)

    def _collect_descendant_blocks(self, heading: Heading) -> list[Heading]:
        result: list[Heading] = []
        for child in heading.children:
            result.append(child)
            result.extend(self._collect_descendant_blocks(child))
        return result

    def _make_chunk(
        self,
        text: str,
        page_num: int,
        heading_path: list[str],
        token_count: int,
    ) -> dict[str, Any]:
        chunk_id = hashlib.sha256(text.encode()).hexdigest()[:16]
        return {
            "chunk_id": f"pdf_{chunk_id}",
            "text": text,
            "heading_path": " > ".join(heading_path) if heading_path else "",
            "page_num": page_num,
            "token_count": token_count,
            "source_type": "text",
            "content_hash": chunk_id,
        }
