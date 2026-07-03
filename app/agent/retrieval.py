from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from qdrant_client import models

from app.client.elasticsearch_client import get_elasticsearch_client
from app.client.embedding_client import get_embedding_client
from app.client.qdrant_client import get_qdrant_client
from app.services.metadata_vector_index_service import METADATA_KNOWLEDGE_COLLECTION
from app.services.warehouse_field_fulltext_index_service import WAREHOUSE_FIELD_INDEX
from app.services.warehouse_field_value_fulltext_index_service import (
    WAREHOUSE_FIELD_VALUE_INDEX,
)
from app.services.warehouse_metric_fulltext_index_service import WAREHOUSE_METRIC_INDEX


FIELD_INFO_TOP_K = 8
METRIC_INFO_TOP_K = 8
FIELD_VALUE_TOP_K = 10
SEMANTIC_TOP_K = 8

MERGED_TOP_K = {
    "metric": 5,
    "column": 12,
    "field_value": 10,
    "table": 8,
}

SOURCE_WEIGHTS = {
    "field_info": 1.0,
    "metric_info": 1.3,
    "field_value": 1.2,
    "semantic": 0.9,
    "metric_relation": 1.1,
    "field_value_relation": 1.0,
}


@dataclass(frozen=True)
class RetrievalItem:
    id: str
    item_type: str
    source: str
    retriever: str
    score: float
    rank: int
    matched_keywords: list[str] = field(default_factory=list)
    payload: dict[str, Any] = field(default_factory=dict)
    evidence: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class MergedRetrievalResult:
    metrics: list[RetrievalItem]
    columns: list[RetrievalItem]
    field_values: list[RetrievalItem]
    tables: list[RetrievalItem]
    all_items: list[RetrievalItem]

    def to_dict(self) -> dict[str, Any]:
        return {
            "metrics": [item.to_dict() for item in self.metrics],
            "columns": [item.to_dict() for item in self.columns],
            "field_values": [item.to_dict() for item in self.field_values],
            "tables": [item.to_dict() for item in self.tables],
            "all_items": [item.to_dict() for item in self.all_items],
        }


def retrieve_field_info(keywords: list[str]) -> list[RetrievalItem]:
    query_text = _build_query_text(keywords)
    if not query_text:
        return []

    items = _retrieve_field_info_from_elasticsearch(query_text, keywords)
    items.extend(
        _retrieve_metadata_knowledge_from_qdrant(
            query_text=query_text,
            keywords=keywords,
            doc_types=["table", "column"],
            source="field_info",
        )
    )
    return items


def retrieve_metric_info(keywords: list[str]) -> list[RetrievalItem]:
    query_text = _build_query_text(keywords)
    if not query_text:
        return []

    items = _retrieve_metric_info_from_elasticsearch(query_text, keywords)
    items.extend(
        _retrieve_metadata_knowledge_from_qdrant(
            query_text=query_text,
            keywords=keywords,
            doc_types=["metric"],
            source="metric_info",
        )
    )
    return items


def retrieve_field_values(keywords: list[str]) -> list[RetrievalItem]:
    expanded_keywords = _expand_field_value_keywords(keywords)
    query_text = _build_query_text(expanded_keywords)
    if not query_text:
        return []

    return _retrieve_field_values_from_elasticsearch(query_text, expanded_keywords)


def merge_retrieval_items(
    field_items: list[RetrievalItem],
    metric_items: list[RetrievalItem],
    value_items: list[RetrievalItem],
) -> MergedRetrievalResult:
    merged: dict[str, RetrievalItem] = {}
    for item in [*field_items, *metric_items, *value_items]:
        _merge_item(merged, item)

    for item in metric_items:
        for relation_item in _build_metric_relation_items(item):
            _merge_item(merged, relation_item)

    for item in value_items:
        relation_item = _build_field_value_relation_item(item)
        if relation_item is not None:
            _merge_item(merged, relation_item)

    all_items = sorted(merged.values(), key=lambda item: item.score, reverse=True)
    metrics = _top_items_by_type(all_items, "metric")
    columns = _top_items_by_type(all_items, "column")
    field_values = _top_items_by_type(all_items, "field_value")
    tables = _top_items_by_type(all_items, "table")
    limited_all_items = [*metrics, *columns, *field_values, *tables]

    return MergedRetrievalResult(
        metrics=metrics,
        columns=columns,
        field_values=field_values,
        tables=tables,
        all_items=limited_all_items,
    )


def _retrieve_field_info_from_elasticsearch(
    query_text: str,
    keywords: list[str],
) -> list[RetrievalItem]:
    response = get_elasticsearch_client().search(
        index=WAREHOUSE_FIELD_INDEX,
        query={
            "multi_match": {
                "query": query_text,
                "fields": ["text", "column_name^2", "description"],
            }
        },
        size=FIELD_INFO_TOP_K,
    )
    return [
        _build_field_item_from_es_hit(hit, rank, keywords)
        for rank, hit in enumerate(response["hits"]["hits"], start=1)
    ]


def _retrieve_metric_info_from_elasticsearch(
    query_text: str,
    keywords: list[str],
) -> list[RetrievalItem]:
    response = get_elasticsearch_client().search(
        index=WAREHOUSE_METRIC_INDEX,
        query={
            "multi_match": {
                "query": query_text,
                "fields": ["text", "metric_name^3", "alias^2", "description"],
            }
        },
        size=METRIC_INFO_TOP_K,
    )
    return [
        _build_metric_item_from_es_hit(hit, rank, keywords)
        for rank, hit in enumerate(response["hits"]["hits"], start=1)
    ]


def _retrieve_field_values_from_elasticsearch(
    query_text: str,
    keywords: list[str],
) -> list[RetrievalItem]:
    response = get_elasticsearch_client().search(
        index=WAREHOUSE_FIELD_VALUE_INDEX,
        query={
            "multi_match": {
                "query": query_text,
                "fields": ["text", "value^3"],
            }
        },
        size=FIELD_VALUE_TOP_K,
    )
    return [
        _build_field_value_item_from_es_hit(hit, rank, keywords)
        for rank, hit in enumerate(response["hits"]["hits"], start=1)
    ]


def _retrieve_metadata_knowledge_from_qdrant(
    query_text: str,
    keywords: list[str],
    doc_types: list[str],
    source: str,
) -> list[RetrievalItem]:
    vector = get_embedding_client().embed(query_text)
    response = get_qdrant_client().query_points(
        collection_name=METADATA_KNOWLEDGE_COLLECTION,
        query=vector,
        query_filter=models.Filter(
            must=[
                models.FieldCondition(
                    key="doc_type",
                    match=models.MatchAny(any=doc_types),
                )
            ]
        ),
        limit=SEMANTIC_TOP_K,
        with_payload=True,
    )
    return [
        _build_item_from_qdrant_point(point, rank, source, keywords)
        for rank, point in enumerate(response.points, start=1)
    ]


def _build_field_item_from_es_hit(
    hit: dict[str, Any],
    rank: int,
    keywords: list[str],
) -> RetrievalItem:
    source = hit["_source"]
    column_id = source["column_id"]
    return RetrievalItem(
        id=f"column:{column_id}",
        item_type="column",
        source="field_info",
        retriever="elasticsearch",
        score=float(hit.get("_score") or 0),
        rank=rank,
        matched_keywords=_matched_keywords(keywords, source.get("text", "")),
        payload=source,
        evidence=[f"字段信息全文召回命中: {column_id}"],
    )


def _build_metric_item_from_es_hit(
    hit: dict[str, Any],
    rank: int,
    keywords: list[str],
) -> RetrievalItem:
    source = hit["_source"]
    metric_id = source["metric_id"]
    return RetrievalItem(
        id=f"metric:{metric_id}",
        item_type="metric",
        source="metric_info",
        retriever="elasticsearch",
        score=float(hit.get("_score") or 0),
        rank=rank,
        matched_keywords=_matched_keywords(keywords, source.get("text", "")),
        payload=source,
        evidence=[f"指标全文召回命中: {source.get('metric_name') or metric_id}"],
    )


def _build_field_value_item_from_es_hit(
    hit: dict[str, Any],
    rank: int,
    keywords: list[str],
) -> RetrievalItem:
    source = hit["_source"]
    column_id = source["column_id"]
    value = source["value"]
    return RetrievalItem(
        id=f"value:{column_id}:{value}",
        item_type="field_value",
        source="field_value",
        retriever="elasticsearch",
        score=float(hit.get("_score") or 0),
        rank=rank,
        matched_keywords=_matched_keywords(keywords, source.get("text", "")),
        payload=source,
        evidence=[f"字段取值全文召回命中: {column_id} = {value}"],
    )


def _build_item_from_qdrant_point(
    point: Any,
    rank: int,
    source: str,
    keywords: list[str],
) -> RetrievalItem:
    payload = point.payload or {}
    doc_type = payload["doc_type"]
    item_type = {"metric": "metric", "column": "column", "table": "table"}[doc_type]
    item_id = payload.get("id") or _build_payload_item_id(payload)
    return RetrievalItem(
        id=item_id,
        item_type=item_type,
        source=source,
        retriever="qdrant",
        score=float(point.score or 0),
        rank=rank,
        matched_keywords=_matched_keywords(keywords, payload.get("text", "")),
        payload=payload,
        evidence=[f"语义召回命中: {item_id}"],
    )


def _merge_item(merged: dict[str, RetrievalItem], item: RetrievalItem) -> None:
    weighted_score = _weighted_rank_score(item)
    if item.id not in merged:
        merged[item.id] = RetrievalItem(
            id=item.id,
            item_type=item.item_type,
            source=item.source,
            retriever=item.retriever,
            score=weighted_score,
            rank=item.rank,
            matched_keywords=list(item.matched_keywords),
            payload=dict(item.payload),
            evidence=list(item.evidence),
        )
        return

    existing = merged[item.id]
    merged[item.id] = RetrievalItem(
        id=existing.id,
        item_type=existing.item_type,
        source=_join_unique([existing.source, item.source]),
        retriever=_join_unique([existing.retriever, item.retriever]),
        score=existing.score + weighted_score,
        rank=min(existing.rank, item.rank),
        matched_keywords=_unique([*existing.matched_keywords, *item.matched_keywords]),
        payload={**item.payload, **existing.payload},
        evidence=_unique([*existing.evidence, *item.evidence]),
    )


def _build_metric_relation_items(item: RetrievalItem) -> list[RetrievalItem]:
    relevant_columns = item.payload.get("relevant_columns") or []
    metric_name = item.payload.get("metric_name") or item.payload.get("metric_id")
    return [
        RetrievalItem(
            id=f"column:{column_id}",
            item_type="column",
            source="metric_relation",
            retriever="relation",
            score=0,
            rank=item.rank,
            matched_keywords=list(item.matched_keywords),
            payload={
                "column_id": column_id,
                "related_metric_id": item.payload.get("metric_id"),
            },
            evidence=[f"指标 {metric_name} 关联字段: {column_id}"],
        )
        for column_id in relevant_columns
    ]


def _build_field_value_relation_item(item: RetrievalItem) -> RetrievalItem | None:
    column_id = item.payload.get("column_id")
    if not column_id:
        return None

    return RetrievalItem(
        id=f"column:{column_id}",
        item_type="column",
        source="field_value_relation",
        retriever="relation",
        score=0,
        rank=item.rank,
        matched_keywords=list(item.matched_keywords),
        payload={
            "column_id": column_id,
            "table_id": item.payload.get("table_id"),
            "related_value": item.payload.get("value"),
        },
        evidence=[
            f"字段取值 {item.payload.get('value')} 属于字段: {column_id}",
        ],
    )


def _top_items_by_type(
    items: list[RetrievalItem],
    item_type: str,
) -> list[RetrievalItem]:
    return [
        item
        for item in items
        if item.item_type == item_type
    ][: MERGED_TOP_K[item_type]]


def _weighted_rank_score(item: RetrievalItem) -> float:
    return (1 / max(item.rank, 1)) * SOURCE_WEIGHTS.get(item.source, 1.0)


def _build_query_text(keywords: list[str]) -> str:
    return " ".join(keyword.strip() for keyword in keywords if keyword.strip())


def _expand_field_value_keywords(keywords: list[str]) -> list[str]:
    expanded_keywords: list[str] = []
    for keyword in keywords:
        normalized_keyword = keyword.strip()
        if not normalized_keyword:
            continue
        expanded_keywords.append(normalized_keyword)
        for suffix in ("地区", "区域"):
            if normalized_keyword.endswith(suffix):
                expanded_keywords.append(normalized_keyword[: -len(suffix)])

    return _unique(expanded_keywords)


def _matched_keywords(keywords: list[str], text: str) -> list[str]:
    return [keyword for keyword in keywords if keyword and keyword in text]


def _build_payload_item_id(payload: dict[str, Any]) -> str:
    if payload["doc_type"] == "metric":
        return f"metric:{payload['metric_id']}"
    if payload["doc_type"] == "column":
        return f"column:{payload['column_id']}"
    return f"table:{payload['table_id']}"


def _join_unique(values: list[str]) -> str:
    return ",".join(_unique(part for value in values for part in value.split(",")))


def _unique(values) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        if value and value not in seen:
            result.append(value)
            seen.add(value)

    return result
