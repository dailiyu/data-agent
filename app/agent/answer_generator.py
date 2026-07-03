import json
from collections.abc import Sequence
from typing import Any, Protocol

from langchain_core.messages import BaseMessage, HumanMessage

from app.agent.keyword_expander import create_chat_model
from app.utils.prompt_loader import render_prompt


class AnswerChatModel(Protocol):
    def invoke(self, input: Sequence[BaseMessage]) -> Any:
        pass


class AnswerGenerator:
    def __init__(self, chat_model: AnswerChatModel | None = None) -> None:
        self._chat_model = chat_model or create_chat_model()

    def generate(self, state: dict[str, Any]) -> str:
        prompt = build_answer_generation_prompt(state)
        response = self._chat_model.invoke([HumanMessage(content=prompt)])
        return parse_answer_generation_response(_message_content(response))


def generate_answer(
    state: dict[str, Any],
    answer_generator: AnswerGenerator | None = None,
) -> str:
    generator = answer_generator or AnswerGenerator()
    return generator.generate(state)


def build_answer_generation_prompt(state: dict[str, Any]) -> str:
    final_sql = state.get("corrected_sql") or state.get("generated_sql") or ""
    return render_prompt(
        "answer_generation",
        question=state.get("resolved_question") or state.get("question", ""),
        original_question=state.get("question", ""),
        memory_context=state.get("memory_context", "无历史会话。"),
        sql=final_sql,
        execution_result=_to_json(state.get("execution_result", [])),
        extra_context=_to_json(state.get("extra_context", [])),
        error=state.get("error") or "",
    )


def parse_answer_generation_response(content: str) -> str:
    payload = json.loads(content)
    if not isinstance(payload, dict):
        raise ValueError("Answer generation response must be a JSON object")

    answer = payload.get("answer")
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("Answer generation response must contain non-empty answer")

    return answer.strip()


def _message_content(response: Any) -> str:
    content = getattr(response, "content", response)
    if isinstance(content, str):
        return content

    raise ValueError("LLM response content must be a string")


def _to_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2)
