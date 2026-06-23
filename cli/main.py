from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Optional

import click
import httpx


API_BASE = "http://localhost:8000"
TOKEN = ""


def get_headers() -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    return headers


@click.group()
@click.option("--api", default=API_BASE, help="API base URL")
@click.option("--token", default="", help="Auth token")
@click.version_option("0.1.0")
def cli(api: str, token: str) -> None:
    global API_BASE, TOKEN
    API_BASE = api.rstrip("/")
    TOKEN = token


@cli.command()
def health() -> None:
    """Check API health status."""
    resp = httpx.get(f"{API_BASE}/health", timeout=10)
    data = resp.json()
    click.echo(f"Status: {data['status']}")
    click.echo(f"Uptime: {data.get('uptime_seconds', 0):.1f}s")
    if "dependencies" in data:
        for name, status in data["dependencies"].items():
            icon = "✓" if status.get("healthy") else "✗"
            click.echo(f"  {icon} {name}: {status.get('state', 'unknown')}")


@cli.command()
@click.argument("query")
@click.option("--session", default="", help="Session ID")
@click.option("--stream", is_flag=True, help="Stream response")
def chat(query: str, session: str, stream: bool) -> None:
    """Send a chat query to the chatbot."""
    payload = {"query": query, "session_id": session, "stream": stream}

    with httpx.Client() as client:
        resp = client.post(
            f"{API_BASE}/chat",
            json=payload,
            headers=get_headers(),
            timeout=60,
        )

        if resp.status_code == 403:
            data = resp.json()
            click.echo(f"Blocked by security: {data.get('jailbreak_type', 'unknown')}")
            sys.exit(1)
        elif resp.status_code == 429:
            click.echo("Budget exceeded or rate limited")
            sys.exit(1)
        elif resp.status_code != 200:
            click.echo(f"Error: {resp.status_code} - {resp.text}")
            sys.exit(1)

        data = resp.json()
        click.echo(f"\n{data.get('answer', 'No response')}")
        if data.get("citations"):
            click.echo("\nCitations:")
            for c in data["citations"]:
                click.echo(f"  - {c}")
        if data.get("session_id"):
            click.echo(f"\nSession: {data['session_id']}")


@cli.command()
@click.argument("filepath", type=click.Path(exists=True))
@click.option("--auth-level", default=2, type=int, help="Auth level (0-4)")
def upload(filepath: str, auth_level: int) -> None:
    """Upload a document for ingestion."""
    path = Path(filepath)

    with httpx.Client() as client:
        with open(path, "rb") as f:
            files = {"file": (path.name, f, "application/octet-stream")}
            resp = client.post(
                f"{API_BASE}/documents/upload",
                files=files,
                headers={"Authorization": f"Bearer {TOKEN}"} if TOKEN else {},
                timeout=120,
            )

        if resp.status_code != 200:
            click.echo(f"Upload failed: {resp.status_code} - {resp.text}")
            sys.exit(1)

        data = resp.json()
        click.echo(f"Uploaded: {data['filename']}")
        click.echo(f"  Size: {data['size_bytes']:,} bytes")
        click.echo(f"  Doc ID: {data.get('doc_id', 'N/A')}")


@cli.command()
def documents() -> None:
    """List all uploaded documents."""
    resp = httpx.get(
        f"{API_BASE}/documents",
        headers=get_headers(),
        timeout=30,
    )

    if resp.status_code != 200:
        click.echo(f"Failed: {resp.status_code}")
        sys.exit(1)

    data = resp.json()
    docs = data.get("documents", [])
    click.echo(f"Total documents: {data.get('total', len(docs))}")
    for doc in docs:
        click.echo(f"  [{doc.get('doc_id', '?')[:8]}] {doc.get('filename', 'unknown')}")
        click.echo(f"       Size: {doc.get('size_bytes', 0):,} bytes")


@cli.command()
@click.argument("rating", type=int)
@click.option("--session", default="", help="Session ID")
@click.option("--query", default="", help="Original query")
@click.option("--comment", default="", help="Optional comment")
def feedback(rating: int, session: str, query: str, comment: str) -> None:
    """Submit feedback (rating 1-5)."""
    payload = {
        "session_id": session,
        "query": query,
        "answer": "",
        "rating": rating,
        "chunk_ids": [],
        "comment": comment,
    }

    resp = httpx.post(
        f"{API_BASE}/feedback",
        json=payload,
        headers=get_headers(),
        timeout=30,
    )

    if resp.status_code == 200:
        data = resp.json()
        click.echo(f"Feedback recorded: {data.get('message', 'OK')}")
    else:
        click.echo(f"Failed: {resp.status_code}")


@cli.command()
def metrics() -> None:
    """Show Prometheus metrics."""
    resp = httpx.get(f"{API_BASE}/admin/metrics", timeout=30)
    if resp.status_code == 200:
        for line in resp.text.split("\n"):
            if line and not line.startswith("#") and not line.startswith("go_") and not line.startswith("process_"):
                click.echo(line)
    else:
        click.echo(f"Failed: {resp.status_code}")


@cli.command()
@click.option("--limit", default=10, type=int, help="Number of recent entries")
def feedback_recent(limit: int) -> None:
    """Show recent feedback entries."""
    resp = httpx.get(
        f"{API_BASE}/feedback/recent?limit={limit}",
        headers=get_headers(),
        timeout=30,
    )

    if resp.status_code != 200:
        click.echo(f"Failed: {resp.status_code}")
        sys.exit(1)

    data = resp.json()
    for entry in data.get("feedback", []):
        click.echo(f"[{entry.get('rating', '?')}] {entry.get('query', '')[:60]}")


if __name__ == "__main__":
    cli()
