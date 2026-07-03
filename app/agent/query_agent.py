from collections.abc import AsyncIterator, Iterator
from typing import Any

from app.agent.graph import build_async_keyword_graph, build_keyword_graph
from app.agent.keyword_expander import KeywordExpander
from app.agent.state import AgentStreamEvent


def stream_keyword_expansion(
    question: str,
    keyword_expander: KeywordExpander | None = None,
) -> Iterator[AgentStreamEvent]:
    yield AgentStreamEvent("question_received", {"question": question})

    graph = build_keyword_graph(keyword_expander)
    for update in graph.stream({"question": question}, stream_mode="updates"):
        event = _build_event_from_graph_update(update)
        if event is None:
            continue
        yield event
        if event.type == "keywords_extracted":
            yield AgentStreamEvent("keywords_expanding", {})
        if event.type == "error":
            return


async def async_stream_keyword_expansion(
    question: str,
    keyword_expander: KeywordExpander | None = None,
) -> AsyncIterator[AgentStreamEvent]:
    yield AgentStreamEvent("question_received", {"question": question})

    graph = build_async_keyword_graph(keyword_expander)
    async for update in graph.astream({"question": question}, stream_mode="updates"):
        event = _build_event_from_graph_update(update)
        if event is None:
            continue
        yield event
        if event.type == "keywords_extracted":
            yield AgentStreamEvent("keywords_expanding", {})
        if event.type == "error":
            return


def _build_event_from_graph_update(update: dict[str, Any]) -> AgentStreamEvent | None:
    if "extract_keywords" in update:
        return AgentStreamEvent(
            "keywords_extracted",
            {"keywords": update["extract_keywords"].get("extracted_keywords", [])},
        )

    if "expand_keywords" in update:
        expanded_state = update["expand_keywords"]
        if expanded_state.get("error"):
            return AgentStreamEvent("error", {"message": expanded_state["error"]})

    if "finalize_keywords" in update:
        return AgentStreamEvent(
            "keywords_expanded",
            {"keywords": update["finalize_keywords"].get("expanded_keywords", [])},
        )

    return None
