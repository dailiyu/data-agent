import json
import os
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from langchain_core.messages import BaseMessage, HumanMessage
from langchain_openai import ChatOpenAI

from app.config import load_app_config
from app.utils.prompt_loader import render_prompt


class ChatModel(Protocol):
    def invoke(self, input: Sequence[BaseMessage]) -> Any:
        pass

    async def ainvoke(self, input: Sequence[BaseMessage]) -> Any:
        pass


@dataclass(frozen=True)
class LLMSettings:
    base_url: str
    model: str
    api_key: str
    timeout: float


def get_llm_settings() -> LLMSettings:
    llm_config = load_app_config().get("llm", {})
    base_url = llm_config.get("base_url")
    if not base_url:
        raise ValueError("Missing llm.base_url in app config")

    model = llm_config.get("model")
    if not model:
        raise ValueError("Missing llm.model in app config")

    api_key = llm_config.get("api_key")
    api_key_env = llm_config.get("api_key_env")
    if not api_key and not api_key_env:
        raise ValueError("Missing llm.api_key or llm.api_key_env in app config")

    if not api_key:
        api_key = os.getenv(api_key_env)
    if not api_key:
        raise ValueError(f"Missing LLM API key environment variable: {api_key_env}")

    timeout = float(llm_config.get("timeout", 60))
    return LLMSettings(
        base_url=base_url,
        model=model,
        api_key=api_key,
        timeout=timeout,
    )


def create_chat_model(settings: LLMSettings | None = None) -> ChatOpenAI:
    resolved_settings = settings or get_llm_settings()
    return ChatOpenAI(
        model=resolved_settings.model,
        api_key=resolved_settings.api_key,
        base_url=resolved_settings.base_url,
        timeout=resolved_settings.timeout,
        temperature=0,
    )


class KeywordExpander:
    def __init__(self, chat_model: ChatModel | None = None) -> None:
        self._chat_model = chat_model or create_chat_model()

    def expand(self, question: str, extracted_keywords: list[str]) -> list[str]:
        prompt = _build_keyword_expansion_prompt(question, extracted_keywords)
        response = self._chat_model.invoke([HumanMessage(content=prompt)])
        return parse_keyword_expansion_response(_message_content(response))

    async def expand_async(
        self,
        question: str,
        extracted_keywords: list[str],
    ) -> list[str]:
        prompt = _build_keyword_expansion_prompt(question, extracted_keywords)
        response = await self._chat_model.ainvoke([HumanMessage(content=prompt)])
        return parse_keyword_expansion_response(_message_content(response))


def _build_keyword_expansion_prompt(
    question: str,
    extracted_keywords: list[str],
) -> str:
    return render_prompt(
        "keyword_expansion",
        question=question,
        extracted_keywords=json.dumps(extracted_keywords, ensure_ascii=False),
    )


def parse_keyword_expansion_response(content: str) -> list[str]:
    payload = json.loads(content)
    if not isinstance(payload, dict):
        raise ValueError("Keyword expansion response must be a JSON object")

    keywords = payload.get("keywords")
    if not isinstance(keywords, list):
        raise ValueError("Keyword expansion response must contain keywords list")

    return _deduplicate_keywords(keywords)


def _message_content(response: Any) -> str:
    content = getattr(response, "content", response)
    if isinstance(content, str):
        return content

    raise ValueError("LLM response content must be a string")


def _deduplicate_keywords(values: list[object]) -> list[str]:
    keywords: list[str] = []
    seen: set[str] = set()
    for value in values:
        if not isinstance(value, str):
            continue
        keyword = value.strip()
        if keyword and keyword not in seen:
            keywords.append(keyword)
            seen.add(keyword)

    return keywords
