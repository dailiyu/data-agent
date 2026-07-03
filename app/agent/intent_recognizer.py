import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from langchain_core.messages import BaseMessage, HumanMessage

from app.agent.keyword_expander import create_chat_model
from app.utils.prompt_loader import render_prompt


SQL_QUERY_TERMS = {
    "查询",
    "统计",
    "多少",
    "销售额",
    "订单量",
    "客单价",
    "销售件数",
    "查一下",
    "看一下",
}
METADATA_QUERY_TERMS = {
    "是什么",
    "含义",
    "口径",
    "怎么计算",
    "怎么算",
    "有哪些表",
    "有哪些字段",
    "指标解释",
}
CHITCHAT_TERMS = {
    "你好",
    "您好",
    "hello",
    "hi",
    "在吗",
    "我叫什么",
    "我叫啥",
    "我的名字是什么",
    "我名字是什么",
}
UNSUPPORTED_TERMS = {"写一首诗", "写诗", "讲笑话", "画图", "写代码"}


class IntentChatModel(Protocol):
    def invoke(self, input: Sequence[BaseMessage]) -> Any:
        pass


@dataclass(frozen=True)
class IntentResult:
    intent: str
    confidence: float
    reason: str
    answer: str | None = None


class IntentRecognizer:
    def __init__(self, chat_model: IntentChatModel | None = None) -> None:
        self._chat_model = chat_model or create_chat_model()

    def recognize(self, question: str) -> IntentResult:
        rule_result = recognize_intent_by_rule(question)
        if rule_result is not None:
            return rule_result

        prompt = render_prompt("intent_recognition", question=question)
        response = self._chat_model.invoke([HumanMessage(content=prompt)])
        return parse_intent_response(_message_content(response))


def recognize_intent(
    question: str,
    recognizer: IntentRecognizer | None = None,
) -> IntentResult:
    rule_result = recognize_intent_by_rule(question)
    if rule_result is not None:
        return rule_result

    resolved_recognizer = recognizer or IntentRecognizer()
    return resolved_recognizer.recognize(question)


def recognize_intent_by_rule(question: str) -> IntentResult | None:
    normalized_question = question.strip().lower()
    if not normalized_question:
        return IntentResult(
            intent="unsupported",
            confidence=1.0,
            reason="用户问题为空",
            answer="请先输入一个数据分析问题。",
        )

    if _contains_any(normalized_question, METADATA_QUERY_TERMS):
        return IntentResult(
            intent="metadata_query",
            confidence=0.9,
            reason="用户询问指标、字段或表的含义",
            answer="我已识别到这是元数据或指标解释问题。当前版本已具备元数据检索能力，下一步可以接入元数据问答链路来直接解释指标和字段。",
        )

    if normalized_question in CHITCHAT_TERMS or _contains_any(
        normalized_question,
        CHITCHAT_TERMS,
    ):
        return IntentResult(
            intent="chitchat",
            confidence=0.9,
            reason="用户在进行简单问候",
            answer="你好，我是掌柜问数助手。你可以问我类似“查询华东地区销售额”的数据问题。",
        )

    if _contains_any(normalized_question, UNSUPPORTED_TERMS):
        return IntentResult(
            intent="unsupported",
            confidence=0.85,
            reason="用户问题超出当前数据问答范围",
            answer="当前我主要支持数据查询和元数据问答，暂不处理这类任务。",
        )

    if _contains_any(normalized_question, SQL_QUERY_TERMS):
        return IntentResult(
            intent="sql_query",
            confidence=0.88,
            reason="用户希望查询或统计数据",
        )

    return None


def parse_intent_response(content: str) -> IntentResult:
    payload = json.loads(content)
    if not isinstance(payload, dict):
        raise ValueError("Intent recognition response must be a JSON object")

    intent = payload.get("intent")
    if intent not in {"sql_query", "metadata_query", "chitchat", "unsupported"}:
        raise ValueError("Unsupported intent returned by LLM")

    confidence = payload.get("confidence", 0.0)
    reason = payload.get("reason", "")
    answer = payload.get("answer")
    return IntentResult(
        intent=intent,
        confidence=float(confidence),
        reason=str(reason),
        answer=answer if isinstance(answer, str) else None,
    )


def _contains_any(text: str, terms: set[str]) -> bool:
    return any(term.lower() in text for term in terms)


def _message_content(response: Any) -> str:
    content = getattr(response, "content", response)
    if isinstance(content, str):
        return content

    raise ValueError("LLM response content must be a string")
