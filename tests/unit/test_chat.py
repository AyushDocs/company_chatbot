from __future__ import annotations

import pytest
from unittest.mock import patch, AsyncMock
from chat.history_compactor import HistoryCompactor
from chat.entity_tracker import EntityTracker
from chat.prompt_builder import PromptBuilder
from chat.response_streamer import ResponseStreamer
from auth.models import AuthContext, AuthLevel


class TestHistoryCompactor:
    @pytest.mark.asyncio
    async def test_empty_history(self):
        compactor = HistoryCompactor()
        result = await compactor.compact([])
        assert result == ""

    @pytest.mark.asyncio
    async def test_short_history_uncompacted(self):
        compactor = HistoryCompactor()
        history = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there"},
        ]
        result = await compactor.compact(history)
        assert "User: Hello" in result
        assert "Assistant: Hi there" in result

    @pytest.mark.asyncio
    async def test_long_history_with_mock_llm(self):
        mock_llm = AsyncMock()
        mock_resp = AsyncMock()
        mock_resp.content = "Conversation about Q3 budget."
        mock_llm.ainvoke.return_value = mock_resp

        compactor = HistoryCompactor(cheap_llm=mock_llm)
        history = [{"role": "user", "content": f"Message {i} " * 20} for i in range(20)]

        result = await compactor.compact(history, max_tokens=10)
        mock_llm.ainvoke.assert_called_once()
        assert "Q3 budget" in result


class TestEntityTracker:
    def test_extract_dates(self):
        tracker = EntityTracker()
        entities = tracker.extract("The report is due 2024-03-15 and we have Q2 2024 targets.")
        date_entities = [e for e in entities if e["type"] == "date" or e["type"] == "quarter"]
        assert len(date_entities) >= 2

    def test_extract_monetary(self):
        tracker = EntityTracker()
        entities = tracker.extract("The project costs $1,500,000 and $500K in reserves.")
        money = [e for e in entities if e["type"] == "monetary"]
        assert len(money) >= 1

    def test_extract_percentages(self):
        tracker = EntityTracker()
        entities = tracker.extract("We achieved 95.5% accuracy and 80% recall.")
        pcts = [e for e in entities if e["type"] == "percentage"]
        assert len(pcts) == 2

    def test_session_persistence(self):
        tracker = EntityTracker()
        tracker.extract("Project Alpha launched in 2024-01-15.", "s1")
        tracker.extract("Project Alpha needs $1M funding.", "s1")
        active = tracker.get_active_entities("s1")
        alpha_entities = [e for e in active if e["name"] == "Project Alpha"]
        assert len(alpha_entities) == 1

    def test_no_duplicates(self):
        tracker = EntityTracker()
        tracker.extract("Project Alpha is great.", "s2")
        tracker.extract("Project Alpha is wonderful.", "s2")
        active = tracker.get_active_entities("s2")
        alpha = [e for e in active if e["name"] == "Project Alpha"]
        assert len(alpha) == 1


class TestPromptBuilder:
    def test_basic_prompt(self):
        builder = PromptBuilder()
        auth = AuthContext(user_id="u1", level=AuthLevel.INTERNAL, roles=["user"])
        messages = builder.build(query="What is the budget?", auth=auth, chunks=[])
        assert len(messages) == 2
        assert messages[0]["role"] == "system"
        assert messages[1]["role"] == "user"
        assert "What is the budget?" in messages[1]["content"]
        assert "INTERNAL" in messages[0]["content"]

    def test_prompt_with_chunks(self):
        builder = PromptBuilder()
        auth = AuthContext(user_id="u1", level=AuthLevel.CONFIDENTIAL, roles=["analyst"])
        chunks = [
            {"text": "Budget is $5M", "heading_path": "Finance > Budget", "file_name": "budget.pdf"},
            {"text": "Revenue grew 12%", "heading_path": "Finance > Revenue", "file_name": "report.docx"},
        ]
        messages = builder.build(query="Tell me finances", auth=auth, chunks=chunks)
        system = messages[0]["content"]
        assert "Budget is $5M" in system
        assert "Finance > Budget" in system
        assert "CONFIDENTIAL" in system

    def test_prompt_with_entities(self):
        builder = PromptBuilder()
        auth = AuthContext(user_id="u1", level=AuthLevel.PUBLIC, roles=[])
        entities = [{"name": "2024-03-15", "type": "date"}, {"name": "$1.5M", "type": "monetary"}]
        messages = builder.build(query="Summarize", auth=auth, chunks=[], entities=entities)
        system = messages[0]["content"]
        assert "2024-03-15" in system
        assert "$1.5M" in system

    def test_prompt_with_history(self):
        builder = PromptBuilder()
        auth = AuthContext(user_id="u1", level=AuthLevel.INTERNAL, roles=["user"])
        messages = builder.build(
            query="Follow up question",
            auth=auth,
            chunks=[],
            history="User: What is X?\nAssistant: X is Y.",
        )
        assert len(messages) == 3
        assert "X is Y" in messages[1]["content"]


class TestResponseStreamer:
    @pytest.mark.asyncio
    async def test_stream_thought(self):
        streamer = ResponseStreamer()
        result = await streamer.stream_thought("Analyzing query...")
        assert '"type": "thought"' in result
        assert "Analyzing query..." in result

    @pytest.mark.asyncio
    async def test_stream_token(self):
        streamer = ResponseStreamer()
        result = await streamer.stream_token("Hello")
        assert '"type": "token"' in result
        assert '"content": "Hello"' in result

    @pytest.mark.asyncio
    async def test_stream_final(self):
        streamer = ResponseStreamer()
        result = await streamer.stream_final({"answer": "Done", "citations": [], "groundness_score": 0.9, "chunks": []})
        assert '"type": "final"' in result
        assert '"answer": "Done"' in result

    @pytest.mark.asyncio
    async def test_stream_error(self):
        streamer = ResponseStreamer()
        result = await streamer.stream_error("Something went wrong")
        assert '"type": "error"' in result
        assert "Something went wrong" in result

    @pytest.mark.asyncio
    async def test_stream_tool_call(self):
        streamer = ResponseStreamer()
        result = await streamer.stream_tool_call("retrieve", {"query": "budget"})
        assert '"type": "tool_call"' in result
        assert "retrieve" in result
