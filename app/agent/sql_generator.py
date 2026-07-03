import json
from collections.abc import Sequence
from typing import Any, Protocol

from langchain_core.messages import BaseMessage, HumanMessage

from app.agent.keyword_expander import create_chat_model
from app.utils.prompt_loader import render_prompt


class SqlChatModel(Protocol):
    def invoke(self, input: Sequence[BaseMessage]) -> Any:
        pass


class SqlGenerator:
    def __init__(self, chat_model: SqlChatModel | None = None) -> None:
        self._chat_model = chat_model or create_chat_model()

    def generate(self, state: dict[str, Any]) -> str:
        prompt = build_sql_generation_prompt(state)
        response = self._chat_model.invoke([HumanMessage(content=prompt)])
        return parse_sql_generation_response(_message_content(response))


def generate_sql(
    state: dict[str, Any],
    sql_generator: SqlGenerator | None = None,
) -> str:
    generator = sql_generator or SqlGenerator()
    return generator.generate(state)


def build_sql_generation_prompt(state: dict[str, Any]) -> str:
    return render_prompt(
        "sql_generation",
        question=state.get("resolved_question") or state.get("question", ""),
        original_question=state.get("question", ""),
        memory_context=state.get("memory_context", "无历史会话。"),
        metrics=_to_json(state.get("filtered_metric_results", [])),
        tables=_to_json(state.get("filtered_table_results", [])),
        field_values=_to_json(_get_field_values(state)),
        extra_context=_to_json(state.get("extra_context", [])),
    )


def parse_sql_generation_response(content: str) -> str:
    payload = json.loads(content)
    if not isinstance(payload, dict):
        raise ValueError("SQL generation response must be a JSON object")

    sql = payload.get("sql")
    if not isinstance(sql, str) or not sql.strip():
        raise ValueError("SQL generation response must contain non-empty sql")

    return sql.strip()


def _message_content(response: Any) -> str:
    content = getattr(response, "content", response)
    if isinstance(content, str):
        return content

    raise ValueError("LLM response content must be a string")


def _to_json(value: Any) -> str:
    return json.dumps(_jsonable(value), ensure_ascii=False, indent=2)


def _jsonable(value: Any) -> Any:
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if isinstance(value, list):
        return [_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}

    return value


def _get_field_values(state: dict[str, Any]) -> list[Any]:
    merged_results = state.get("merged_retrieval_results")
    if merged_results is None:
        return []

    return merged_results.field_values
