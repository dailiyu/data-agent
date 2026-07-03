import json
from collections.abc import Sequence
from typing import Any, Protocol

from langchain_core.messages import BaseMessage, HumanMessage

from app.agent.keyword_expander import create_chat_model
from app.utils.prompt_loader import render_prompt


class SqlCorrectionChatModel(Protocol):
    def invoke(self, input: Sequence[BaseMessage]) -> Any:
        pass


class SqlCorrector:
    def __init__(self, chat_model: SqlCorrectionChatModel | None = None) -> None:
        self._chat_model = chat_model or create_chat_model()

    def correct(self, state: dict[str, Any]) -> str:
        prompt = build_sql_correction_prompt(state)
        response = self._chat_model.invoke([HumanMessage(content=prompt)])
        return parse_sql_correction_response(_message_content(response))


def correct_sql(
    state: dict[str, Any],
    sql_corrector: SqlCorrector | None = None,
) -> str:
    corrector = sql_corrector or SqlCorrector()
    return corrector.correct(state)


def build_sql_correction_prompt(state: dict[str, Any]) -> str:
    return render_prompt(
        "sql_correction",
        question=state.get("resolved_question") or state.get("question", ""),
        generated_sql=state.get("generated_sql", ""),
        validation_error=state.get("sql_validation_error", ""),
        extra_context=json.dumps(state.get("extra_context", []), ensure_ascii=False, indent=2),
    )


def parse_sql_correction_response(content: str) -> str:
    payload = json.loads(content)
    if not isinstance(payload, dict):
        raise ValueError("SQL correction response must be a JSON object")

    sql = payload.get("sql")
    if not isinstance(sql, str) or not sql.strip():
        raise ValueError("SQL correction response must contain non-empty sql")

    return sql.strip()


def _message_content(response: Any) -> str:
    content = getattr(response, "content", response)
    if isinstance(content, str):
        return content

    raise ValueError("LLM response content must be a string")
