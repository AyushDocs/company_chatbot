from __future__ import annotations

import hashlib
import re
from typing import Any


class ScannedPDFParser:
    def __init__(self, min_chunk_tokens: int = 50) -> None:
        self.min_chunk_tokens = min_chunk_tokens
        self._tesseract_available = False
        try:
            import pytesseract  # noqa: F401
            self._tesseract_available = True
        except ImportError:
            pass

    def parse(self, file_path: str) -> list[dict[str, Any]]:
        if self._tesseract_available:
            return self._parse_with_tesseract(file_path)
        return [{"text": "[OCR not available — install pytesseract]", "chunk_id": "ocr_unavailable", "source_type": "error"}]

    def _parse_with_tesseract(self, file_path: str) -> list[dict[str, Any]]:
        import pytesseract
        import fitz
        from pdf2image import convert_from_path

        doc = fitz.open(file_path)
        images = convert_from_path(file_path, dpi=300)
        chunks: list[dict[str, Any]] = []

        for page_num, image in enumerate(images):
            ocr_data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
            text = pytesseract.image_to_string(image)
            confidence = self._avg_confidence(ocr_data)

            if not text.strip():
                continue

            paragraphs = re.split(r'\n\s*\n', text.strip())
            for para in paragraphs:
                para = para.strip()
                if not para or len(para.split()) < self.min_chunk_tokens:
                    continue
                chunk_id = hashlib.sha256(para.encode()).hexdigest()[:16]
                chunks.append({
                    "chunk_id": f"ocr_{chunk_id}",
                    "text": para,
                    "heading_path": f"Page {page_num + 1} (OCR)",
                    "page_num": page_num,
                    "token_count": len(para.split()),
                    "source_type": "text",
                    "ocr_confidence": round(confidence, 2),
                    "content_hash": chunk_id,
                })

        doc.close()
        return chunks

    def _avg_confidence(self, ocr_data: dict) -> float:
        confs = [c for c in ocr_data.get("conf", []) if c > -1]
        return sum(confs) / len(confs) if confs else 0.0
