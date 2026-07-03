import json
from collections.abc import Sequence
from typing import Any, Protocol

from langchain_core.messages import BaseMessage, HumanMessage

from app.agent.keyword_expander import create_chat_model
from app.utils.prompt_loader import render_prompt


class QuestionResolverChatModel(Protocol):
    def invoke(self, input: Sequence[BaseMessage]) -> Any:
        pass


class QuestionResolver:
    def __init__(self, chat_model: QuestionResolverChatModel | None = None) -> None:
        self._chat_model = chat_model or create_chat_model()

    def resolve(self, question: str, memory_context: str) -> str:
        if _should_keep_original_question(question):
            return question

        if not memory_context or memory_context == "无历史会话。":
            return question

        prompt = render_prompt(
            "question_resolution",
            question=question,
            memory_context=memory_context,
        )
        response = self._chat_model.invoke([HumanMessage(content=prompt)])
        return parse_question_resolution_response(_message_content(response))


def resolve_question(
    question: str,
    memory_context: str,
    resolver: QuestionResolver | None = None,
) -> str:
    resolved_resolver = resolver or QuestionResolver()
    return resolved_resolver.resolve(question, memory_context)


def parse_question_resolution_response(content: str) -> str:
    payload = json.loads(content)
    if not isinstance(payload, dict):
        raise ValueError("Question resolution response must be a JSON object")

    resolved_question = payload.get("resolved_question")
    if not isinstance(resolved_question, str) or not resolved_question.strip():
        raise ValueError(
            "Question resolution response must contain non-empty resolved_question",
        )

    return resolved_question.strip()


def _message_content(response: Any) -> str:
    content = getattr(response, "content", response)
    if isinstance(content, str):
        return content

    raise ValueError("LLM response content must be a string")


def _should_keep_original_question(question: str) -> bool:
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
