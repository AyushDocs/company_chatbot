#!/usr/bin/env python3
"""Bulk document ingestion script."""
from __future__ import annotations

import argparse


def main():
    parser = argparse.ArgumentParser(description="Ingest documents into the chatbot")
    parser.add_argument("paths", nargs="+", help="Paths to documents or directories")
    parser.add_argument("--auth-level", type=int, default=1, help="Auth level for documents")
    parser.add_argument("--db", default="sqlite+aiosqlite:///./data/chatbot.db", help="Database URL")
    args = parser.parse_args()
    print(f"Ingesting {len(args.paths)} paths with auth level {args.auth_level}...")
    # TODO: Phase 1 implementation


if __name__ == "__main__":
    main()
