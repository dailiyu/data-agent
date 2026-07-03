from __future__ import annotations

from dataclasses import asdict, dataclass, field
import re
from threading import Lock
from typing import Any


MAX_MEMORY_TURNS = 5


@dataclass(frozen=True)
class ConversationTurn:
    question: str
    resolved_question: str
    intent: str
    final_sql: str
    final_answer: str
    metrics: list[str] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)
    field_values: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ConversationMemoryStore:
    def __init__(self, max_turns: int = MAX_MEMORY_TURNS) -> None:
        self._max_turns = max_turns
        self._turns_by_session: dict[str, list[ConversationTurn]] = {}
        self._lock = Lock()

    def load(self, session_id: str) -> list[ConversationTurn]:
        if not session_id:
            return []

        with self._lock:
            return list(self._turns_by_session.get(session_id, []))

    def append(self, session_id: str, turn: ConversationTurn) -> None:
        if not session_id:
            return

        with self._lock:
            turns = [*self._turns_by_session.get(session_id, []), turn]
            self._turns_by_session[session_id] = turns[-self._max_turns :]

    def reset(self, session_id: str) -> None:
        if not session_id:
            return

        with self._lock:
            self._turns_by_session.pop(session_id, None)

    def reset_all(self) -> None:
        with self._lock:
            self._turns_by_session.clear()


memory_store = ConversationMemoryStore()


def load_session_memory(session_id: str) -> list[dict[str, Any]]:
    return [turn.to_dict() for turn in memory_store.load(session_id)]


def save_session_memory(session_id: str, state: dict[str, Any]) -> None:
    turn = build_conversation_turn(state)
    if not turn.question and not turn.final_answer:
        return

    memory_store.append(session_id, turn)


def reset_session_memory(session_id: str) -> None:
    memory_store.reset(session_id)


def build_memory_context(turns: list[dict[str, Any]]) -> str:
    if not turns:
        return "无历史会话。"

    lines: list[str] = []
    for index, turn in enumerate(turns, start=1):
        lines.append(f"第 {index} 轮：")
        lines.append(f"- 用户问题：{turn.get('question', '')}")
        resolved_question = turn.get("resolved_question") or turn.get("question", "")
        if resolved_question and resolved_question != turn.get("question"):
            lines.append(f"- 补全问题：{resolved_question}")
        if turn.get("intent"):
            lines.append(f"- 意图：{turn['intent']}")
        if turn.get("metrics"):
            lines.append(f"- 命中指标：{', '.join(turn['metrics'])}")
        if turn.get("columns"):
            lines.append(f"- 相关字段：{', '.join(turn['columns'])}")
        if turn.get("field_values"):
            lines.append(f"- 字段取值：{', '.join(turn['field_values'])}")
        if turn.get("final_sql"):
            lines.append(f"- SQL：{turn['final_sql']}")
        if turn.get("final_answer"):
            lines.append(f"- 回答：{turn['final_answer']}")

    return "\n".join(lines)


def build_conversation_turn(state: dict[str, Any]) -> ConversationTurn:
    return ConversationTurn(
        question=state.get("question", ""),
        resolved_question=state.get("resolved_question") or state.get("question", ""),
        intent=state.get("intent", ""),
        final_sql=state.get("corrected_sql") or state.get("generated_sql") or "",
        final_answer=state.get("final_answer", ""),
        metrics=_item_labels(state.get("filtered_metric_results", [])),
        columns=_item_labels(state.get("filtered_table_results", [])),
        field_values=_field_value_labels(state),
    )


def build_session_facts(question: str, turns: list[dict[str, Any]]) -> dict[str, Any]:
    facts: dict[str, Any] = {}
    if _is_asking_user_name(question.strip()):
        facts["asked_fact"] = "user_name"
        facts["user_name"] = _extract_latest_user_name(turns)

    return facts


def _item_labels(items: list[Any]) -> list[str]:
    labels: list[str] = []
    for item in items:
        payload = _item_payload(item)
        label = (
            payload.get("metric_name")
            or payload.get("metric_id")
            or payload.get("column_id")
            or payload.get("table_id")
            or payload.get("id")
        )
        if isinstance(label, str) and label:
            labels.append(label)

    return _deduplicate(labels)[:8]


def _is_asking_user_name(question: str) -> bool:
    return any(
        term in question
        for term in {
            "我叫什么",
            "我叫啥",
            "我的名字是什么",
            "我名字是什么",
            "你知道我叫什么",
        }
    )


def _extract_latest_user_name(turns: list[dict[str, Any]]) -> str | None:
    for turn in reversed(turns):
        for text in (turn.get("question", ""), turn.get("resolved_question", "")):
            user_name = _extract_user_name(text)
            if user_name:
                return user_name

    return None


def _extract_user_name(text: str) -> str | None:
    if _is_asking_user_name(text):
        return None

    match = re.search(r"(?:我叫|我的名字(?:叫|是))([\u4e00-\u9fa5A-Za-z0-9_·]{1,20})", text)
    if match is None:
        return None

    return match.group(1).strip()


def _field_value_labels(state: dict[str, Any]) -> list[str]:
    merged_results = state.get("merged_retrieval_results")
    if merged_results is None:
        return []

    labels: list[str] = []
    for item in getattr(merged_results, "field_values", []):
        payload = _item_payload(item)
        column_id = payload.get("column_id")
        value = payload.get("value")
        if column_id and value:
            labels.append(f"{column_id}={value}")

    return _deduplicate(labels)[:8]


def _item_payload(item: Any) -> dict[str, Any]:
    if hasattr(item, "payload"):
        payload = item.payload
        return payload if isinstance(payload, dict) else {}
    if isinstance(item, dict):
        payload = item.get("payload", item)
        return payload if isinstance(payload, dict) else {}

    return {}


def _deduplicate(values: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        if value not in seen:
            result.append(value)
            seen.add(value)

    return result
