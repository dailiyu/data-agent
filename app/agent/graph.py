from collections.abc import Awaitable, Callable
from typing import Any

from langgraph.graph import END, StateGraph

from app.agent.answer_generator import generate_answer
from app.agent.context_builder import build_extra_context
from app.agent.direct_answer_generator import generate_direct_answer
from app.agent.filtering import filter_metric_items, filter_table_items
from app.agent.intent_recognizer import recognize_intent
from app.agent.keyword_expander import KeywordExpander
from app.agent.keyword_extractor import extract_keywords
from app.agent.memory import (
    build_memory_context,
    load_session_memory,
    save_session_memory,
)
from app.agent.question_resolver import resolve_question
from app.agent.retrieval import (
    merge_retrieval_items,
    retrieve_field_info,
    retrieve_field_values,
    retrieve_metric_info,
)
from app.agent.sql_generator import generate_sql
from app.agent.sql_corrector import correct_sql
from app.agent.sql_executor import execute_sql_query
from app.agent.sql_validator import validate_sql_statement
from app.agent.state import QueryAgentState


KeywordExpanderFn = Callable[[str, list[str]], list[str]]
AsyncKeywordExpanderFn = Callable[[str, list[str]], Awaitable[list[str]]]


def build_keyword_graph(
    keyword_expander: KeywordExpander | None = None,
):
    expander = keyword_expander or KeywordExpander()
    graph = StateGraph(QueryAgentState)
    graph.add_node("extract_keywords", _extract_keywords_node)
    graph.add_node("expand_keywords", _build_expand_keywords_node(expander))
    graph.add_node("finalize_keywords", _finalize_keywords_node)
    graph.set_entry_point("extract_keywords")
    graph.add_edge("extract_keywords", "expand_keywords")
    graph.add_conditional_edges(
        "expand_keywords",
        _route_after_expand_keywords,
        {"finalize_keywords": "finalize_keywords", END: END},
    )
    graph.add_edge("finalize_keywords", END)
    return graph.compile()


def build_async_keyword_graph(
    keyword_expander: KeywordExpander | None = None,
):
    expander = keyword_expander or KeywordExpander()
    graph = StateGraph(QueryAgentState)
    graph.add_node("extract_keywords", _extract_keywords_node)
    graph.add_node("expand_keywords", _build_async_expand_keywords_node(expander))
    graph.add_node("finalize_keywords", _finalize_keywords_node)
    graph.set_entry_point("extract_keywords")
    graph.add_edge("extract_keywords", "expand_keywords")
    graph.add_conditional_edges(
        "expand_keywords",
        _route_after_expand_keywords,
        {"finalize_keywords": "finalize_keywords", END: END},
    )
    graph.add_edge("finalize_keywords", END)
    return graph.compile()


def build_query_agent_graph():
    graph = StateGraph(QueryAgentState)
    graph.add_node("load_memory", _load_memory_node)
    graph.add_node("resolve_question", _resolve_question_node)
    graph.add_node("recognize_intent", _recognize_intent_node)
    graph.add_node("extract_keywords", _extract_keywords_node)
    graph.add_node("retrieve_field_info", _retrieve_field_info_node)
    graph.add_node("retrieve_metric_info", _retrieve_metric_info_node)
    graph.add_node("retrieve_field_values", _retrieve_field_values_node)
    graph.add_node("merge_retrieval_info", _merge_retrieval_info_node)
    graph.add_node("filter_metric_info", _filter_metric_info_node)
    graph.add_node("filter_table_info", _filter_table_info_node)
    graph.add_node("add_extra_context", _add_extra_context_node)
    graph.add_node("generate_sql", _generate_sql_node)
    graph.add_node("validate_sql", _validate_sql_node)
    graph.add_node("correct_sql", _correct_sql_node)
    graph.add_node("execute_sql", _execute_sql_node)
    graph.add_node("generate_answer", _generate_answer_node)
    graph.add_node("generate_direct_answer", _generate_direct_answer_node)
    graph.add_node("save_memory", _save_memory_node)

    graph.set_entry_point("load_memory")
    graph.add_edge("load_memory", "resolve_question")
    graph.add_edge("resolve_question", "recognize_intent")
    graph.add_conditional_edges(
        "recognize_intent",
        _route_after_recognize_intent,
        {
            "extract_keywords": "extract_keywords",
            "generate_direct_answer": "generate_direct_answer",
        },
    )
    graph.add_edge("extract_keywords", "retrieve_field_info")
    graph.add_edge("extract_keywords", "retrieve_metric_info")
    graph.add_edge("extract_keywords", "retrieve_field_values")
    graph.add_edge("retrieve_field_info", "merge_retrieval_info")
    graph.add_edge("retrieve_metric_info", "merge_retrieval_info")
    graph.add_edge("retrieve_field_values", "merge_retrieval_info")
    graph.add_edge("merge_retrieval_info", "filter_metric_info")
    graph.add_edge("merge_retrieval_info", "filter_table_info")
    graph.add_edge("filter_metric_info", "add_extra_context")
    graph.add_edge("filter_table_info", "add_extra_context")
    graph.add_edge("add_extra_context", "generate_sql")
    graph.add_edge("generate_sql", "validate_sql")
    graph.add_conditional_edges(
        "validate_sql",
        _route_after_validate_sql,
        {
            "correct_sql": "correct_sql",
            "execute_sql": "execute_sql",
        },
    )
    graph.add_edge("correct_sql", "execute_sql")
    graph.add_edge("execute_sql", "generate_answer")
    graph.add_edge("generate_answer", "save_memory")
    graph.add_edge("generate_direct_answer", "save_memory")
    graph.add_edge("save_memory", END)
    return graph.compile()


def get_query_agent_graph_mermaid() -> str:
    return build_query_agent_graph().get_graph().draw_mermaid()


def _load_memory_node(state: QueryAgentState) -> dict[str, Any]:
    turns = load_session_memory(state.get("session_id", ""))
    return {
        "memory_turns": turns,
        "memory_context": build_memory_context(turns),
    }


def _resolve_question_node(state: QueryAgentState) -> dict[str, Any]:
    question = state["question"]
    try:
        resolved_question = resolve_question(
            question=question,
            memory_context=state.get("memory_context", ""),
        )
    except Exception:
        resolved_question = question

    return {"resolved_question": resolved_question}


def _recognize_intent_node(state: QueryAgentState) -> dict[str, Any]:
    result = recognize_intent(_get_working_question(state))
    return {
        "intent": result.intent,
        "intent_confidence": result.confidence,
        "intent_reason": result.reason,
    }


def _route_after_recognize_intent(state: QueryAgentState) -> str:
    if state.get("intent") == "sql_query":
        return "extract_keywords"

    return "generate_direct_answer"


def _extract_keywords_node(state: QueryAgentState) -> dict[str, Any]:
    return {
        "extracted_keywords": extract_keywords(_get_working_question(state)),
        "error": None,
    }


def _build_expand_keywords_node(
    expander: KeywordExpander,
) -> Callable[[QueryAgentState], dict[str, Any]]:
    def expand_keywords_node(state: QueryAgentState) -> dict[str, Any]:
        try:
            keywords = expander.expand(
                question=_get_working_question(state),
                extracted_keywords=state.get("extracted_keywords", []),
            )
        except Exception as exc:
            return {"error": str(exc)}

        return {"expanded_keywords": keywords, "error": None}

    return expand_keywords_node


def _build_async_expand_keywords_node(
    expander: KeywordExpander,
) -> Callable[[QueryAgentState], Any]:
    async def expand_keywords_node(state: QueryAgentState) -> dict[str, Any]:
        try:
            keywords = await expander.expand_async(
                question=_get_working_question(state),
                extracted_keywords=state.get("extracted_keywords", []),
            )
        except Exception as exc:
            return {"error": str(exc)}

        return {"expanded_keywords": keywords, "error": None}

    return expand_keywords_node


def _finalize_keywords_node(state: QueryAgentState) -> dict[str, Any]:
    final_keywords = _merge_keywords(
        state.get("extracted_keywords", []),
        state.get("expanded_keywords", []),
    )
    return {"expanded_keywords": final_keywords}


def _route_after_expand_keywords(state: QueryAgentState) -> str:
    if state.get("error"):
        return END

    return "finalize_keywords"


def _merge_keywords(
    extracted_keywords: list[str],
    expanded_keywords: list[str],
) -> list[str]:
    keywords: list[str] = []
    seen: set[str] = set()
    for keyword in [*extracted_keywords, *expanded_keywords]:
        normalized_keyword = keyword.strip()
        if normalized_keyword and normalized_keyword not in seen:
            keywords.append(normalized_keyword)
            seen.add(normalized_keyword)

    return keywords


def _retrieve_field_info_node(state: QueryAgentState) -> dict[str, Any]:
    return {"field_info_results": retrieve_field_info(_get_retrieval_keywords(state))}


def _retrieve_metric_info_node(state: QueryAgentState) -> dict[str, Any]:
    return {"metric_info_results": retrieve_metric_info(_get_retrieval_keywords(state))}


def _retrieve_field_values_node(state: QueryAgentState) -> dict[str, Any]:
    return {"field_value_results": retrieve_field_values(_get_retrieval_keywords(state))}


def _merge_retrieval_info_node(state: QueryAgentState) -> dict[str, Any]:
    return {
        "merged_retrieval_results": merge_retrieval_items(
            field_items=state.get("field_info_results", []),
            metric_items=state.get("metric_info_results", []),
            value_items=state.get("field_value_results", []),
        )
    }


def _filter_metric_info_node(state: QueryAgentState) -> dict[str, Any]:
    merged_results = state.get("merged_retrieval_results")
    if merged_results is None:
        return {"filtered_metric_results": []}

    return {
        "filtered_metric_results": filter_metric_items(
            question=_get_working_question(state),
            keywords=_get_retrieval_keywords(state),
            metrics=merged_results.metrics,
        )
    }


def _filter_table_info_node(state: QueryAgentState) -> dict[str, Any]:
    merged_results = state.get("merged_retrieval_results")
    if merged_results is None:
        return {"filtered_table_results": []}

    return {
        "filtered_table_results": filter_table_items(
            keywords=_get_retrieval_keywords(state),
            metrics=state.get("filtered_metric_results") or merged_results.metrics,
            columns=[*merged_results.tables, *merged_results.columns],
            field_values=merged_results.field_values,
        )
    }


def _add_extra_context_node(state: QueryAgentState) -> dict[str, Any]:
    return {"extra_context": build_extra_context(state)}


def _generate_sql_node(state: QueryAgentState) -> dict[str, Any]:
    try:
        return {"generated_sql": generate_sql(state), "error": None}
    except Exception as exc:
        return {"generated_sql": "", "error": str(exc)}


def _validate_sql_node(state: QueryAgentState) -> dict[str, Any]:
    sql = state.get("corrected_sql") or state.get("generated_sql", "")
    result = validate_sql_statement(sql)
    return {"sql_validation_error": result.error}


def _route_after_validate_sql(state: QueryAgentState) -> str:
    if state.get("sql_validation_error"):
        return "correct_sql"

    return "execute_sql"


def _correct_sql_node(state: QueryAgentState) -> dict[str, Any]:
    try:
        corrected_sql = correct_sql(state)
    except Exception as exc:
        return {"corrected_sql": "", "error": str(exc)}

    validation_result = validate_sql_statement(corrected_sql)
    return {
        "corrected_sql": corrected_sql,
        "sql_validation_error": validation_result.error,
        "error": validation_result.error,
    }


def _execute_sql_node(state: QueryAgentState) -> dict[str, Any]:
    if state.get("sql_validation_error"):
        return {"execution_result": [], "error": state["sql_validation_error"]}

    sql = state.get("corrected_sql") or state.get("generated_sql", "")
    try:
        return {"execution_result": execute_sql_query(sql), "error": None}
    except Exception as exc:
        return {"execution_result": [], "error": str(exc)}


def _generate_answer_node(state: QueryAgentState) -> dict[str, Any]:
    try:
        return {"final_answer": generate_answer(state)}
    except Exception as exc:
        return {
            "final_answer": "",
            "error": str(exc),
        }


def _generate_direct_answer_node(state: QueryAgentState) -> dict[str, Any]:
    try:
        return {"final_answer": generate_direct_answer(state)}
    except Exception as exc:
        return {"final_answer": "", "error": str(exc)}


def _save_memory_node(state: QueryAgentState) -> dict[str, Any]:
    save_session_memory(state.get("session_id", ""), state)
    return {"memory_saved": True}


def _get_retrieval_keywords(state: QueryAgentState) -> list[str]:
    return state.get("expanded_keywords") or state.get("extracted_keywords", [])


def _get_working_question(state: QueryAgentState) -> str:
    return state.get("resolved_question") or state["question"]
