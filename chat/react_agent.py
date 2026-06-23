from __future__ import annotations

import json
import logging
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph, MessagesState
from langgraph.prebuilt import ToolNode

from auth.models import AuthContext
from core.config import settings
from chat.prompt_builder import PromptBuilder
from chat.entity_tracker import EntityTracker
from chat.history_compactor import HistoryCompactor
from retrieval.hybrid_retriever import hybrid_retriever
from retrieval.reranker import reranker
from retrieval.hyde import hyde
from ingestion.embedding import dense_embedder

logger = logging.getLogger(__name__)


class ReActAgent:
    def __init__(self) -> None:
        self.llm = ChatOpenAI(
            model=settings.openai_model,
            api_key=settings.openai_api_key,
            temperature=0.3,
        )
        self.cheap_llm = ChatOpenAI(
            model=settings.openai_cheap_model,
            api_key=settings.openai_api_key,
            temperature=0.2,
        )
        self.prompt_builder = PromptBuilder()
        self.entity_tracker = EntityTracker()
        self.history_compactor = HistoryCompactor(cheap_llm=self.cheap_llm)
        self._setup_graph()

    def _setup_graph(self) -> None:
        tools = self._create_tools()
        self.tool_node = ToolNode(tools)
        self.llm_with_tools = self.llm.bind_tools(tools)

        workflow = StateGraph(MessagesState)

        workflow.add_node("agent", self._call_agent)
        workflow.add_node("tools", self.tool_node)

        workflow.set_entry_point("agent")
        workflow.add_conditional_edges(
            "agent",
            self._should_continue,
            {"continue": "tools", "end": END},
        )
        workflow.add_edge("tools", "agent")

        self.app = workflow.compile(checkpointer=MemorySaver())

    def _create_tools(self):
        @tool
        async def retrieve_documents(query: str, top_k: int = 5) -> str:
            """Search company documents for information relevant to the query."""
            hypo = await hyde.generate_hypothetical_doc(query)
            results = await hybrid_retriever.retrieve(hypo, top_k=settings.top_k_initial)
            reranked = await reranker.rerank(query, results, top_k=settings.top_k_rerank)
            if not reranked:
                return json.dumps({"results": [], "message": "No relevant documents found."})
            return json.dumps({
                "results": [
                    {
                        "chunk_id": r.get("chunk_id"),
                        "text": r.get("text", "")[:2000],
                        "score": r.get("rerank_score", r.get("score", 0)),
                        "heading_path": r.get("heading_path", ""),
                        "source_type": r.get("source_type", "text"),
                        "auth_level": r.get("auth_level", 0),
                    }
                    for r in reranked
                ],
            })

        @tool
        async def calculate(expression: str) -> str:
            """Evaluate a mathematical expression. Use for calculations."""
            try:
                result = eval(expression, {"__builtins__": {}}, {})
                return str(result)
            except Exception as e:
                return f"Error: {e}"

        @tool
        def get_current_time() -> str:
            """Get the current date and time."""
            import datetime
            return datetime.datetime.now().isoformat()

        return [retrieve_documents, calculate, get_current_time]

    async def _call_agent(self, state: MessagesState) -> dict[str, Any]:
        messages = state["messages"]
        response = await self.llm_with_tools.ainvoke(messages)
        return {"messages": [response]}

    def _should_continue(self, state: MessagesState) -> str:
        messages = state["messages"]
        last_message = messages[-1]
        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            return "continue"
        return "end"

    async def run(
        self,
        query: str,
        auth: AuthContext,
        session_id: str,
        chat_history: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        compacted_history = ""
        if chat_history:
            compacted_history = await self.history_compactor.compact(chat_history)

        entities = self.entity_tracker.get_active_entities(session_id)

        messages = self.prompt_builder.build(
            query=query,
            auth=auth,
            chunks=[],
            history=compacted_history,
            entities=entities,
        )

        config = {"configurable": {"thread_id": session_id}}

        try:
            final_state = await self.app.ainvoke(
                {"messages": messages},
                config,
            )
            final_answer = final_state["messages"][-1].content
        except Exception as e:
            logger.error(f"ReAct agent error: {e}")
            final_answer = "I don't know."

        self.entity_tracker.extract(query, session_id)
        if final_answer:
            self.entity_tracker.extract(final_answer, session_id)

        if "I don't know" not in final_answer and len(final_answer.strip()) < 10:
            final_answer = "I don't know."

        return {
            "answer": final_answer,
            "chunks": [],
            "citations": [],
            "groundness_score": 0.0,
            "thoughts": [],
        }


react_agent = ReActAgent()
