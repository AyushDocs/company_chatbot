from __future__ import annotations

from retrieval.hybrid_retriever import rrf_merge
from retrieval.query_router import QueryRouter, QueryIntent


def test_rrf_merge_empty():
    result = rrf_merge([], [])
    assert result == []


def test_rrf_merge_one_side():
    docs = [{"chunk_id": "a", "text": "doc a"}, {"chunk_id": "b", "text": "doc b"}]
    result = rrf_merge(docs, [])
    assert len(result) == 2
    assert result[0]["chunk_id"] == "a"


def test_rrf_merge_both_sides():
    dense = [
        {"chunk_id": "a", "text": "doc a", "score": 0.9},
        {"chunk_id": "b", "text": "doc b", "score": 0.8},
    ]
    bm25 = [
        {"chunk_id": "b", "text": "doc b", "bm25_score": 10.0},
        {"chunk_id": "c", "text": "doc c", "bm25_score": 8.0},
    ]
    result = rrf_merge(dense, bm25)
    assert len(result) == 3
    ids = [r["chunk_id"] for r in result]
    assert "a" in ids
    assert "b" in ids
    assert "c" in ids
    # b should have higher RRF score since it's in both sets
    b_entry = [r for r in result if r["chunk_id"] == "b"][0]
    a_entry = [r for r in result if r["chunk_id"] == "a"][0]
    assert b_entry["rrf_score"] > a_entry["rrf_score"]


def test_rrf_merge_ordering():
    dense = [{"chunk_id": f"d{i}", "text": f"d{i}"} for i in range(5)]
    bm25 = [{"chunk_id": f"b{i}", "text": f"b{i}"} for i in range(5)]
    result = rrf_merge(dense, bm25, k=60)
    assert len(result) == 10
    for i, doc in enumerate(result):
        assert doc["rank"] == i + 1


def test_query_router_casual():
    router = QueryRouter()
    result = router._rule_based_classify("hello")
    assert result == QueryIntent.CASUAL


def test_query_router_code():
    router = QueryRouter()
    result = router._rule_based_classify("write a python function to sort a list")
    assert result == QueryIntent.CODE


def test_query_router_math():
    router = QueryRouter()
    result = router._rule_based_classify("calculate the average of these numbers")
    assert result == QueryIntent.MATH_CALC


def test_query_router_financial():
    router = QueryRouter()
    result = router._rule_based_classify("what was our revenue in Q4 2024")
    assert result == QueryIntent.FINANCIAL


def test_query_router_table():
    router = QueryRouter()
    result = router._rule_based_classify("show me a table comparing products by price")
    assert result == QueryIntent.TABLE_QUESTION


def test_query_router_summary():
    router = QueryRouter()
    result = router._rule_based_classify("summarize the quarterly report")
    assert result == QueryIntent.SUMMARIZATION


def test_query_router_unknown():
    router = QueryRouter()
    result = router._rule_based_classify("asdf")
    assert result == QueryIntent.UNKNOWN


def test_query_router_fact_lookup_unrecognized():
    router = QueryRouter()
    result = router._rule_based_classify("what does the employee handbook say about vacation policy")
    assert result is None  # falls through to LLM or default
