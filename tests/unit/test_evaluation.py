from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock
from evaluation.ragas_metrics import RAGASEvaluator
from evaluation.secondary_judge import SecondaryJudge
from evaluation.groundness_checker import GroundnessChecker
from evaluation.feedback_loop import FeedbackLoop


class TestFeedbackLoop:
    def test_record_feedback_positive(self):
        loop = FeedbackLoop()
        entry = loop.record_feedback("s1", "q1", "a1", rating=5, chunk_ids=["c1", "c2"])
        assert entry["rating"] == 5
        assert loop.get_feedback_stats()["total"] == 1

    def test_record_feedback_negative(self):
        loop = FeedbackLoop()
        loop.record_feedback("s1", "q1", "a1", rating=1, chunk_ids=["c1"])
        stats = loop.get_feedback_stats()
        assert stats["negative_pct"] == 1.0

    def test_chunk_score_promotion(self):
        loop = FeedbackLoop()
        loop.record_feedback("s1", "q1", "a1", rating=5, chunk_ids=["good-chunk"])
        assert loop.get_chunk_score("good-chunk") > 1.0

    def test_chunk_score_demotion(self):
        loop = FeedbackLoop()
        loop.record_feedback("s1", "q1", "a1", rating=1, chunk_ids=["bad-chunk"])
        assert loop.get_chunk_score("bad-chunk") < 1.0

    def test_demoted_chunks(self):
        loop = FeedbackLoop()
        for _ in range(6):
            loop.record_feedback("s1", "q1", "a1", rating=1, chunk_ids=["bad"])
        demoted = loop.get_demoted_chunks()
        assert "bad" in demoted

    def test_promoted_chunks(self):
        loop = FeedbackLoop()
        for _ in range(6):
            loop.record_feedback("s1", "q1", "a1", rating=5, chunk_ids=["good"])
        promoted = loop.get_promoted_chunks()
        assert "good" in promoted

    def test_stats_empty(self):
        loop = FeedbackLoop()
        stats = loop.get_feedback_stats()
        assert stats["total"] == 0

    def test_recent_feedback(self):
        loop = FeedbackLoop()
        for i in range(15):
            loop.record_feedback("s1", f"q{i}", f"a{i}", rating=3)
        recent = loop.get_recent_feedback(limit=5)
        assert len(recent) == 5


class TestRAGASEvaluator:
    @pytest.mark.asyncio
    async def test_faithfulness_no_context(self):
        evaluator = RAGASEvaluator.__new__(RAGASEvaluator)
        score = await evaluator.faithfulness("q", "a", [])
        assert score == 0.0

    @pytest.mark.asyncio
    async def test_relevancy_no_context(self):
        evaluator = RAGASEvaluator.__new__(RAGASEvaluator)
        score = await evaluator.relevancy("q", "a", [])
        assert score == 0.0

    @pytest.mark.asyncio
    async def test_context_precision_no_context(self):
        evaluator = RAGASEvaluator.__new__(RAGASEvaluator)
        score = await evaluator.context_precision("q", [])
        assert score == 0.0

    @pytest.mark.asyncio
    async def test_context_recall_no_context(self):
        evaluator = RAGASEvaluator.__new__(RAGASEvaluator)
        score = await evaluator.context_recall("q", "a", [])
        assert score == 0.0

    @pytest.mark.asyncio
    async def test_evaluate_all_no_context(self):
        evaluator = RAGASEvaluator.__new__(RAGASEvaluator)
        result = await evaluator.evaluate_all("q", "a", [])
        assert result["faithfulness"] == 0.0
        assert result["overall"] == 0.0


class TestSecondaryJudge:
    @pytest.mark.asyncio
    async def test_judge_quality_no_client(self):
        judge = SecondaryJudge.__new__(SecondaryJudge)
        judge._client = None
        result = await judge.judge_quality("q", "a")
        assert "quality_score" in result
        assert result["quality_score"] == 3

    @pytest.mark.asyncio
    async def test_judge_safety_no_client(self):
        judge = SecondaryJudge.__new__(SecondaryJudge)
        judge._client = None
        result = await judge.judge_safety("q", "a")
        assert "is_safe" in result
        assert result["is_safe"] is True


class TestGroundnessChecker:
    @pytest.mark.asyncio
    async def test_check_claim_no_context(self):
        checker = GroundnessChecker.__new__(GroundnessChecker)
        result = await checker.check_claim("claim", [])
        assert result["grounded"] is False
        assert result["score"] == 0.0

    @pytest.mark.asyncio
    async def test_check_response_empty(self):
        checker = GroundnessChecker.__new__(GroundnessChecker)
        result = await checker.check_response("", [])
        assert result["overall_score"] == 0.0
