from __future__ import annotations

import json
from typing import Any, AsyncGenerator


class ResponseStreamer:
    MESSAGE_TYPES = {"thought", "token", "error", "final", "tool_call", "tool_result", "search_result"}

    async def stream_thought(self, thought: str) -> str:
        return self._format("thought", {"content": thought})

    async def stream_token(self, token: str) -> str:
        return self._format("token", {"content": token})

    async def stream_tool_call(self, tool_name: str, args: dict[str, Any]) -> str:
        return self._format("tool_call", {"name": tool_name, "args": args})

    async def stream_tool_result(self, tool_name: str, result: Any) -> str:
        return self._format("tool_result", {"name": tool_name, "result": str(result)[:500]})

    async def stream_search_result(self, chunk: dict[str, Any]) -> str:
        return self._format("search_result", {
            "chunk_id": chunk.get("chunk_id"),
            "score": chunk.get("rerank_score", chunk.get("score", 0)),
            "heading_path": chunk.get("heading_path", ""),
        })

    async def stream_error(self, error: str) -> str:
        return self._format("error", {"message": error})

    async def stream_final(self, result: dict[str, Any]) -> str:
        safe_result = {
            "answer": result.get("answer", ""),
            "citations": result.get("citations", []),
            "groundness_score": result.get("groundness_score", 0.0),
            "chunk_ids": [c.get("chunk_id", "") for c in result.get("chunks", [])],
        }
        return self._format("final", safe_result)

    def _format(self, msg_type: str, data: dict[str, Any]) -> str:
        return f"data: {json.dumps({'type': msg_type, **data})}\n\n"


response_streamer = ResponseStreamer()
