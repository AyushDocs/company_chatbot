from __future__ import annotations

import hashlib
import re
from typing import Any
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup, Tag


class HTMLParser:
    TAG_LEVEL = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}

    def __init__(self, min_chunk_tokens: int = 50, max_chunk_tokens: int = 1500) -> None:
        self.min_chunk_tokens = min_chunk_tokens
        self.max_chunk_tokens = max_chunk_tokens

    def parse(self, file_path: str) -> list[dict[str, Any]]:
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            html = f.read()
        return self._parse_html(html, file_path)

    def parse_html_string(self, html: str, base_url: str = "") -> list[dict[str, Any]]:
        return self._parse_html(html, base_url)

    def _parse_html(self, html: str, source: str) -> list[dict[str, Any]]:
        soup = BeautifulSoup(html, "lxml")

        for tag in soup(["script", "style", "nav", "header", "footer", "aside", "noscript"]):
            tag.decompose()

        main_content = soup.find("main") or soup.find("article") or soup.find("body") or soup
        elements = self._extract_elements(main_content)
        chunks = self._chunk_by_headings(elements)
        for chunk in chunks:
            chunk["url"] = source
        return chunks

    def _extract_elements(self, root: Tag) -> list[dict[str, Any]]:
        elements: list[dict[str, Any]] = []

        for el in root.descendants:
            if not isinstance(el, Tag):
                continue

            tag = el.name.lower()

            if tag in self.TAG_LEVEL:
                text = el.get_text(strip=True)
                if text:
                    elements.append({
                        "type": "heading",
                        "text": text,
                        "level": self.TAG_LEVEL[tag],
                        "html_tag": tag,
                    })

            elif tag == "table":
                table_text = self._table_to_markdown(el)
                if table_text.strip():
                    elements.append({
                        "type": "table",
                        "text": table_text,
                        "level": 0,
                    })

            elif tag in ("p", "li", "blockquote", "pre", "code", "div", "section"):
                if tag == "pre":
                    text = el.get_text()
                    elements.append({
                        "type": "code",
                        "text": text,
                        "level": 0,
                        "language": el.get("class", [""])[0] if el.get("class") else "",
                    })
                elif tag in ("p", "li", "blockquote"):
                    text = el.get_text(strip=True)
                    if text and len(text) > 20:
                        elements.append({
                            "type": "text",
                            "text": text,
                            "level": 0,
                        })

        return elements

    def _table_to_markdown(self, table: Tag) -> str:
        rows = table.find_all("tr")
        lines = []
        for row in rows:
            cells = row.find_all(["td", "th"])
            cell_texts = [c.get_text(strip=True) for c in cells]
            lines.append("| " + " | ".join(cell_texts) + " |")
        return "\n".join(lines)

    def _chunk_by_headings(self, elements: list[dict[str, Any]]) -> list[dict[str, Any]]:
        chunks: list[dict[str, Any]] = []
        current_path: list[str] = []
        current_chunk: list[str] = []

        def flush():
            nonlocal current_chunk
            if current_chunk:
                text = "\n\n".join(current_chunk).strip()
                if text and len(text.split()) >= 3:
                    chunk_id = hashlib.sha256(text.encode()).hexdigest()[:16]
                    chunks.append({
                        "chunk_id": f"html_{chunk_id}",
                        "text": text,
                        "heading_path": " > ".join(current_path) if current_path else "",
                        "page_num": 0,
                        "token_count": len(text.split()),
                        "source_type": "text",
                        "content_hash": chunk_id,
                    })
                current_chunk = []

        for elem in elements:
            if elem["type"] == "heading":
                flush()
                level = elem["level"]
                if level <= len(current_path):
                    current_path = current_path[:level - 1]
                current_path.append(elem["text"])
            elif elem["type"] == "table":
                if current_chunk:
                    flush()
                current_chunk.append(elem["text"])
                flush()
            else:
                current_chunk.append(elem["text"])

        flush()
        return chunks
