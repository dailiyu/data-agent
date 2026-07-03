from types import SimpleNamespace

from app.agent.retrieval import (
    MERGED_TOP_K,
    RetrievalItem,
    _build_field_item_from_es_hit,
    _build_field_value_item_from_es_hit,
    _build_item_from_qdrant_point,
    _build_metric_item_from_es_hit,
    _expand_field_value_keywords,
    merge_retrieval_items,
)


def test_build_field_item_from_es_hit():
    item = _build_field_item_from_es_hit(
        {
            "_score": 2.0,
            "_source": {
                "column_id": "fact_order.order_amount",
                "column_name": "order_amount",
                "table_id": "fact_order",
                "text": "订单金额 销售额",
            },
        },
        rank=1,
        keywords=["销售额"],
    )

    assert item.id == "column:fact_order.order_amount"
    assert item.item_type == "column"
    assert item.source == "field_info"
    assert item.retriever == "elasticsearch"
    assert item.matched_keywords == ["销售额"]


def test_build_metric_item_from_es_hit_keeps_relevant_columns():
    item = _build_metric_item_from_es_hit(
        {
            "_score": 3.0,
            "_source": {
                "metric_id": "sales_amount",
                "metric_name": "销售额",
                "relevant_columns": ["fact_order.order_amount"],
                "text": "销售额 订单金额",
            },
        },
        rank=1,
        keywords=["销售额"],
    )

    assert item.id == "metric:sales_amount"
    assert item.item_type == "metric"
    assert item.payload["relevant_columns"] == ["fact_order.order_amount"]


def test_build_field_value_item_from_es_hit_keeps_value():
    item = _build_field_value_item_from_es_hit(
        {
            "_score": 1.5,
            "_source": {
                "column_id": "dim_region.region_name",
                "table_id": "dim_region",
                "value": "华东",
                "text": "地区 华东",
            },
        },
        rank=1,
        keywords=["华东"],
    )

    assert item.id == "value:dim_region.region_name:华东"
    assert item.item_type == "field_value"
    assert item.payload["value"] == "华东"


def test_build_qdrant_items_for_table_column_and_metric():
    table_item = _build_item_from_qdrant_point(
        SimpleNamespace(
            score=0.7,
            payload={
                "doc_type": "table",
                "table_id": "fact_order",
                "text": "订单表",
            },
        ),
        rank=1,
        source="field_info",
        keywords=["订单"],
    )
    column_item = _build_item_from_qdrant_point(
        SimpleNamespace(
            score=0.6,
            payload={
                "doc_type": "column",
                "column_id": "fact_order.order_amount",
                "text": "订单金额",
            },
        ),
        rank=2,
        source="field_info",
        keywords=["订单金额"],
    )
    metric_item = _build_item_from_qdrant_point(
        SimpleNamespace(
            score=0.8,
            payload={
                "doc_type": "metric",
                "metric_id": "sales_amount",
                "text": "销售额",
            },
        ),
        rank=1,
        source="metric_info",
        keywords=["销售额"],
    )

    assert table_item.id == "table:fact_order"
    assert table_item.item_type == "table"
    assert column_item.id == "column:fact_order.order_amount"
    assert column_item.item_type == "column"
    assert metric_item.id == "metric:sales_amount"
    assert metric_item.item_type == "metric"


def test_merge_retrieval_items_merges_duplicate_evidence_and_score():
    first = RetrievalItem(
        id="column:fact_order.order_amount",
        item_type="column",
        source="field_info",
        retriever="elasticsearch",
        score=10,
        rank=1,
        matched_keywords=["订单金额"],
        payload={"column_id": "fact_order.order_amount"},
        evidence=["字段命中订单金额"],
    )
    second = RetrievalItem(
        id="column:fact_order.order_amount",
        item_type="column",
        source="semantic",
        retriever="qdrant",
        score=0.8,
        rank=2,
        matched_keywords=["成交金额"],
        payload={"description": "订单金额"},
        evidence=["语义命中成交金额"],
    )

    result = merge_retrieval_items([first, second], [], [])

    assert len(result.columns) == 1
    merged = result.columns[0]
    assert merged.score == 1.45
    assert merged.source == "field_info,semantic"
    assert merged.retriever == "elasticsearch,qdrant"
    assert merged.matched_keywords == ["订单金额", "成交金额"]
    assert merged.evidence == ["字段命中订单金额", "语义命中成交金额"]


def test_merge_retrieval_items_adds_metric_relation_column():
    metric = RetrievalItem(
        id="metric:sales_amount",
        item_type="metric",
        source="metric_info",
        retriever="elasticsearch",
        score=5,
        rank=1,
        matched_keywords=["销售额"],
        payload={
            "metric_id": "sales_amount",
            "metric_name": "销售额",
            "relevant_columns": ["fact_order.order_amount"],
        },
        evidence=["指标命中销售额"],
    )

    result = merge_retrieval_items([], [metric], [])

    assert result.metrics[0].id == "metric:sales_amount"
    assert result.columns[0].id == "column:fact_order.order_amount"
    assert "指标 销售额 关联字段" in result.columns[0].evidence[0]


def test_merge_retrieval_items_adds_field_value_relation_column():
    field_value = RetrievalItem(
        id="value:dim_region.region_name:华东",
        item_type="field_value",
        source="field_value",
        retriever="elasticsearch",
        score=4,
        rank=1,
        matched_keywords=["华东"],
        payload={
            "column_id": "dim_region.region_name",
            "table_id": "dim_region",
            "value": "华东",
        },
        evidence=["字段取值命中华东"],
    )

    result = merge_retrieval_items([], [], [field_value])

    assert result.field_values[0].id == "value:dim_region.region_name:华东"
    assert result.columns[0].id == "column:dim_region.region_name"
    assert result.columns[0].payload["related_value"] == "华东"


def test_merge_retrieval_items_applies_top_k_limits():
    columns = [
        RetrievalItem(
            id=f"column:table.column_{index}",
            item_type="column",
            source="field_info",
            retriever="elasticsearch",
            score=1,
            rank=index + 1,
        )
        for index in range(MERGED_TOP_K["column"] + 3)
    ]

    result = merge_retrieval_items(columns, [], [])

    assert len(result.columns) == MERGED_TOP_K["column"]


def test_expand_field_value_keywords_removes_region_suffix():
    assert _expand_field_value_keywords(["华东地区", "销售额"]) == [
        "华东地区",
        "华东",
        "销售额",
    ]
