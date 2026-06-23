from __future__ import annotations

import hashlib
from typing import Any


class PDFTableParser:
    def __init__(self) -> None:
        self._camelot_available = False
        try:
            import camelot  # noqa: F401
            self._camelot_available = True
        except ImportError:
            pass

    def parse_tables(self, file_path: str) -> list[dict[str, Any]]:
        if self._camelot_available:
            return self._parse_with_camelot(file_path)
        return self._parse_with_pymupdf(file_path)

    def _parse_with_camelot(self, file_path: str) -> list[dict[str, Any]]:
        import camelot
        tables: list[dict[str, Any]] = []
        try:
            extracted = camelot.read_pdf(file_path, pages="all", flavor="lattice")
            for i, table in enumerate(extracted):
                df = table.df
                md_table = self._df_to_markdown(df)
                chunk_id = hashlib.sha256(md_table.encode()).hexdigest()[:16]
                tables.append({
                    "chunk_id": f"table_{chunk_id}",
                    "text": md_table,
                    "heading_path": f"Table (page {table.parsing_report.get('page', 0)})",
                    "page_num": table.parsing_report.get("page", 0) - 1,
                    "token_count": len(md_table.split()),
                    "source_type": "table",
                    "rows": len(df),
                    "cols": len(df.columns),
                    "content_hash": chunk_id,
                })
        except Exception:
            pass
        return tables

    def _parse_with_pymupdf(self, file_path: str) -> list[dict[str, Any]]:
        import fitz
        doc = fitz.open(file_path)
        tables: list[dict[str, Any]] = []
        for page_num, page in enumerate(doc):
            try:
                found = page.find_tables()
                for table in found:
                    data = table.extract()
                    if not data:
                        continue
                    md_lines = []
                    for i, row in enumerate(data):
                        cells = [str(c).strip() if c else "" for c in row]
                        md_lines.append("| " + " | ".join(cells) + " |")
                        if i == 0:
                            md_lines.append("| " + " | ".join("---" for _ in cells) + " |")
                    md_table = "\n".join(md_lines)
                    if len(md_table.strip()) < 10:
                        continue
                    chunk_id = hashlib.sha256(md_table.encode()).hexdigest()[:16]
                    tables.append({
                        "chunk_id": f"table_{chunk_id}",
                        "text": md_table,
                        "heading_path": f"Table (page {page_num + 1})",
                        "page_num": page_num,
                        "token_count": len(md_table.split()),
                        "source_type": "table",
                        "rows": len(data),
                        "content_hash": chunk_id,
                    })
            except Exception:
                continue
        doc.close()
        return tables

    def _df_to_markdown(self, df) -> str:
        lines = []
        header = "| " + " | ".join(str(c) for c in df.columns) + " |"
        lines.append(header)
        lines.append("| " + " | ".join("---" for _ in df.columns) + " |")
        for _, row in df.iterrows():
            lines.append("| " + " | ".join(str(c) for c in row) + " |")
        return "\n".join(lines)
