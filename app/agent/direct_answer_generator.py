import json
from collections.abc import Sequence
from typing import Any, Protocol

from langchain_core.messages import BaseMessage, HumanMessage

from app.agent.keyword_expander import create_chat_model
from app.agent.memory import build_session_facts
from app.utils.prompt_loader import render_prompt


class DirectAnswerChatModel(Protocol):
    def invoke(self, input: Sequence[BaseMessage]) -> Any:
        pass


class DirectAnswerGenerator:
    def __init__(self, chat_model: DirectAnswerChatModel | None = None) -> None:
        self._chat_model = chat_model or create_chat_model()

    def generate(self, state: dict[str, Any]) -> str:
        prompt = build_direct_answer_prompt(state)
        response = self._chat_model.invoke([HumanMessage(content=prompt)])
        return parse_direct_answer_response(_message_content(response))


def generate_direct_answer(
    state: dict[str, Any],
    direct_answer_generator: DirectAnswerGenerator | None = None,
) -> str:
    generator = direct_answer_generator or DirectAnswerGenerator()
    return generator.generate(state)


def build_direct_answer_prompt(state: dict[str, Any]) -> str:
    question = state.get("resolved_question") or state.get("question", "")
    session_facts = build_session_facts(
        question=state.get("question", ""),
        turns=state.get("memory_turns", []),
    )
    return render_prompt(
        "direct_answer_generation",
        question=question,
        original_question=state.get("question", ""),
        intent=state.get("intent", ""),
        intent_reason=state.get("intent_reason", ""),
        memory_context=state.get("memory_context", "无历史会话。"),
        session_facts=json.dumps(session_facts, ensure_ascii=False, indent=2),
        error=state.get("error") or "",
    )


def parse_direct_answer_response(content: str) -> str:
    payload = json.loads(content)
    if not isinstance(payload, dict):
        raise ValueError("Direct answer response must be a JSON object")

    answer = payload.get("answer")
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("Direct answer response must contain non-empty answer")

    return answer.strip()


def _message_content(response: Any) -> str:
    content = getattr(response, "content", response)
    if isinstance(content, str):
        return content

    raise ValueError("LLM response content must be a string")
