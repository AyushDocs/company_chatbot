from __future__ import annotations

import email
import hashlib
import re
from email.policy import default
from pathlib import Path
from typing import Any


class EmailParser:
    def __init__(self, min_chunk_tokens: int = 50, max_chunk_tokens: int = 1500) -> None:
        self.min_chunk_tokens = min_chunk_tokens
        self.max_chunk_tokens = max_chunk_tokens

    def parse(self, file_path: str) -> list[dict[str, Any]]:
        content = Path(file_path).read_bytes()
        return self.parse_bytes(content, file_path)

    def parse_bytes(self, content: bytes, source: str = "") -> list[dict[str, Any]]:
        msg = email.message_from_bytes(content, policy=default)

        headers = {
            "subject": msg.get("Subject", ""),
            "from": msg.get("From", ""),
            "to": msg.get("To", ""),
            "cc": msg.get("Cc", ""),
            "date": msg.get("Date", ""),
            "message_id": msg.get("Message-ID", ""),
            "references": msg.get("References", ""),
            "in_reply_to": msg.get("In-Reply-To", ""),
        }

        body_parts: list[str] = []
        if msg.is_multipart():
            for part in msg.walk():
                ctype = part.get_content_type()
                if ctype == "text/plain":
                    payload = part.get_content()
                    if payload:
                        body_parts.append(str(payload))
                elif ctype == "text/html":
                    payload = part.get_content()
                    if payload:
                        from bs4 import BeautifulSoup
                        soup = BeautifulSoup(str(payload), "lxml")
                        body_parts.append(soup.get_text(strip=True))
        else:
            ctype = msg.get_content_type()
            payload = msg.get_content()
            if payload:
                if ctype == "text/html":
                    from bs4 import BeautifulSoup
                    soup = BeautifulSoup(str(payload), "lxml")
                    body_parts.append(soup.get_text(strip=True))
                else:
                    body_parts.append(str(payload))

        body = "\n".join(body_parts).strip()
        body = re.sub(r'\n{3,}', '\n\n', body)
        body = re.sub(r'On .+ wrote:\n', '', body)
        body = re.sub(r'>+ .+', '', body)
        body = body.strip()

        chunks = self._chunk_email(headers, body, source)
        return chunks

    def _chunk_email(self, headers: dict[str, str], body: str, source: str) -> list[dict[str, Any]]:
        chunks: list[dict[str, Any]] = []

        header_text = (
            f"Subject: {headers['subject']}\n"
            f"From: {headers['from']}\n"
            f"To: {headers['to']}\n"
            f"Date: {headers['date']}\n"
        )
        if headers.get("cc"):
            header_text += f"Cc: {headers['cc']}\n"

        header_id = hashlib.sha256(header_text.encode()).hexdigest()[:16]
        chunks.append({
            "chunk_id": f"email_header_{header_id}",
            "text": header_text.strip(),
            "heading_path": headers["subject"],
            "page_num": 0,
            "token_count": len(header_text.split()),
            "source_type": "text",
            "email_subject": headers["subject"],
            "email_from": headers["from"],
            "email_date": headers["date"],
            "message_id": headers["message_id"],
            "content_hash": header_id,
        })

        if body:
            paragraphs = re.split(r'\n\s*\n', body)
            current_chunk: list[str] = []
            current_size = 0

            for para in paragraphs:
                para = para.strip()
                if not para:
                    continue
                para_tokens = len(para.split())
                if current_size + para_tokens > self.max_chunk_tokens and current_chunk:
                    text = "\n\n".join(current_chunk)
                    chunk_id = hashlib.sha256(text.encode()).hexdigest()[:16]
                    chunks.append({
                        "chunk_id": f"email_body_{chunk_id}",
                        "text": text,
                        "heading_path": f"{headers['subject']} > Body",
                        "page_num": 0,
                        "token_count": len(text.split()),
                        "source_type": "text",
                        "email_subject": headers["subject"],
                        "content_hash": chunk_id,
                    })
                    current_chunk = []
                    current_size = 0
                current_chunk.append(para)
                current_size += para_tokens

            if current_chunk:
                text = "\n\n".join(current_chunk)
                chunk_id = hashlib.sha256(text.encode()).hexdigest()[:16]
                chunks.append({
                    "chunk_id": f"email_body_{chunk_id}",
                    "text": text,
                    "heading_path": f"{headers['subject']} > Body",
                    "page_num": 0,
                    "token_count": len(text.split()),
                    "source_type": "text",
                    "email_subject": headers["subject"],
                    "content_hash": chunk_id,
                })

        return chunks
