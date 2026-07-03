import re
from collections.abc import Iterable

import jieba


STOP_WORDS = {
    "查询",
    "查看",
    "统计",
    "一下",
    "帮我",
    "请",
    "的",
    "了",
    "和",
    "与",
    "以及",
    "中",
    "里",
    "有哪些",
    "多少",
    "是多少",
}

DOMAIN_KEYWORDS = {
    "销售额",
    "订单量",
    "销售件数",
    "客单价",
    "订单金额",
    "成交金额",
    "销售金额",
}

TOKEN_PATTERN = re.compile(
    r"[A-Za-z_][A-Za-z0-9_.]*"
    r"|\d{4}[-/年]\d{1,2}(?:[-/月]\d{1,2}日?)?"
    r"|\d+(?:\.\d+)?(?:元|件|个|单|天|月|年)?"
)


def extract_keywords(question: str) -> list[str]:
    normalized_question = question.strip()
    if not normalized_question:
        return []

    candidates: list[str] = []
    candidates.extend(
        keyword for keyword in DOMAIN_KEYWORDS if keyword in normalized_question
    )
    candidates.extend(TOKEN_PATTERN.findall(normalized_question))
    candidates.extend(jieba.cut(normalized_question, cut_all=False))

    return _deduplicate(_clean_token(token) for token in candidates)


def _clean_token(token: str) -> str:
    return token.strip(" \t\r\n，。！？；：、,.!?;:()（）[]【】{}")


def _deduplicate(tokens: Iterable[str]) -> list[str]:
    keywords: list[str] = []
    seen: set[str] = set()
    for token in tokens:
        if not token or token in STOP_WORDS or len(token) == 1:
            continue
        if token not in seen:
            keywords.append(token)
            seen.add(token)

    return keywords
