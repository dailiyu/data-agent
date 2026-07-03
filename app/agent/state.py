from dataclasses import dataclass
from typing import Any, TypedDict

from app.agent.retrieval import MergedRetrievalResult, RetrievalItem


class QueryAgentState(TypedDict, total=False):
    session_id: str
    question: str
    resolved_question: str
    memory_turns: list[dict[str, Any]]
    memory_context: str
    intent: str
    intent_confidence: float
    intent_reason: str
    extracted_keywords: list[str]
    expanded_keywords: list[str]
    field_info_results: list[RetrievalItem]
    metric_info_results: list[RetrievalItem]
    field_value_results: list[RetrievalItem]
    merged_retrieval_results: MergedRetrievalResult
    filtered_metric_results: list[RetrievalItem]
    filtered_table_results: list[RetrievalItem]
    extra_context: list[dict[str, Any]]
    generated_sql: str
    sql_validation_error: str | None
    corrected_sql: str
    execution_result: list[dict[str, Any]]
    final_answer: str
    memory_saved: bool
    error: str | None


@dataclass(frozen=True)
class AgentStreamEvent:
    type: str
    data: dict[str, Any]


@dataclass(frozen=True)
class KeywordExpansionResult:
    original_question: str
    extracted_keywords: list[str]
    expanded_keywords: list[str]
