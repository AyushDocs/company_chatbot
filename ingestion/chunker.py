from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from ingestion.deduplicator import Deduplicator
from ingestion.embedding import dense_embedder, BM25Index
from ingestion.parsers import (
    CodeParser,
    DOCXParser,
    EmailParser,
    HTMLParser,
    PDFParser,
    TextParser,
)
from ingestion.parsers.pdf_table_parser import PDFTableParser
from ingestion.parsers.scanned_pdf_parser import ScannedPDFParser


FILE_TYPE_MAP: dict[str, str] = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".doc": "docx",
    ".py": "code",
    ".js": "code",
    ".ts": "code",
    ".tsx": "code",
    ".jsx": "code",
    ".java": "code",
    ".cpp": "code",
    ".c": "code",
    ".h": "code",
    ".rs": "code",
    ".go": "code",
    ".rb": "code",
    ".php": "code",
    ".swift": "code",
    ".kt": "code",
    ".cs": "code",
    ".sh": "code",
    ".sql": "code",
    ".html": "html",
    ".htm": "html",
    ".xhtml": "html",
    ".eml": "email",
    ".msg": "email",
    ".txt": "text",
    ".md": "code",
    ".rst": "code",
    ".json": "code",
    ".yaml": "code",
    ".yml": "code",
    ".xml": "code",
    ".csv": "text",
    ".tsv": "text",
}


def detect_file_type(file_path: str) -> str:
    ext = Path(file_path).suffix.lower()
    return FILE_TYPE_MAP.get(ext, "text")


def get_parser(file_type: str, file_path: str = ""):
    parsers = {
        "pdf": PDFParser,
        "docx": DOCXParser,
        "code": CodeParser,
        "html": HTMLParser,
        "email": EmailParser,
        "text": TextParser,
    }
    cls = parsers.get(file_type)
    if cls is None:
        raise ValueError(f"Unsupported file type: {file_type}")
    return cls()


def chunk_document(file_path: str, file_type: str = "", **kwargs) -> list[dict[str, Any]]:
    if not file_type:
        file_type = detect_file_type(file_path)
    parser = get_parser(file_type, file_path)
    chunks = parser.parse(file_path)

    path = Path(file_path)
    for chunk in chunks:
        chunk["doc_id"] = kwargs.get("doc_id", hashlib.md5(file_path.encode()).hexdigest()[:16])
        chunk["file_path"] = str(file_path)
        chunk["file_name"] = path.name
        chunk["file_type"] = file_type

    return chunks


class IngestionPipeline:
    def __init__(self) -> None:
        self.pdf_table_parser = PDFTableParser()
        self.scanned_parser = ScannedPDFParser()
        self.deduplicator = Deduplicator()

    def process_file(self, file_path: str, doc_id: str = "", auth_level: int = 0) -> list[dict[str, Any]]:
        file_type = detect_file_type(file_path)
        chunks: list[dict[str, Any]] = []

        # Main content chunks
        parser = get_parser(file_type)
        main_chunks = parser.parse(file_path)
        chunks.extend(main_chunks)

        # Tables (PDF only)
        if file_type == "pdf":
            try:
                table_chunks = self.pdf_table_parser.parse_tables(file_path)
                chunks.extend(table_chunks)
            except Exception:
                pass

        # Deduplicate
        chunks = self.deduplicator.deduplicate(chunks)

        # Enrich
        path = Path(file_path)
        for chunk in chunks:
            chunk["doc_id"] = doc_id or hashlib.md5(file_path.encode()).hexdigest()[:16]
            chunk["file_path"] = str(file_path)
            chunk["file_name"] = path.name
            chunk["file_type"] = file_type
            chunk["auth_level"] = auth_level
            if "chunk_id" not in chunk:
                chunk["chunk_id"] = hashlib.sha256(chunk.get("text", "").encode()).hexdigest()[:16]

        return chunks

    def process_batch(self, file_paths: list[str], auth_level: int = 0) -> list[list[dict[str, Any]]]:
        return [self.process_file(fp, auth_level=auth_level) for fp in file_paths]
