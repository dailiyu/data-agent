from app.agent.filtering import filter_metric_items, filter_table_items
from app.agent.retrieval import RetrievalItem


def _metric(metric_id: str, metric_name: str, score: float = 1) -> RetrievalItem:
    return RetrievalItem(
        id=f"metric:{metric_id}",
        item_type="metric",
        source="metric_info",
        retriever="elasticsearch",
        score=score,
        rank=1,
        payload={
            "metric_id": metric_id,
            "metric_name": metric_name,
            "alias": [],
            "relevant_columns": [f"fact_order.{metric_id}"],
        },
    )


def _column(column_id: str, score: float = 1) -> RetrievalItem:
    return RetrievalItem(
        id=f"column:{column_id}",
        item_type="column",
        source="field_info",
        retriever="elasticsearch",
        score=score,
        rank=1,
        payload={"column_id": column_id},
    )


def test_filter_metric_items_keeps_direct_metric_match():
    metrics = [
        _metric("sales_amount", "销售额", score=1),
        _metric("avg_order_amount", "客单价", score=10),
    ]

    result = filter_metric_items("查询销售额", ["销售额"], metrics)

    assert [item.id for item in result] == ["metric:sales_amount"]


def test_filter_metric_items_keeps_multiple_direct_metric_matches():
    metrics = [
        _metric("sales_amount", "销售额", score=1),
        _metric("order_count", "订单量", score=1),
        _metric("avg_order_amount", "客单价", score=10),
    ]

    result = filter_metric_items("查询销售额和订单量", ["销售额", "订单量"], metrics)

    assert {item.id for item in result} == {
        "metric:sales_amount",
        "metric:order_count",
    }


def test_filter_table_items_keeps_metric_columns_and_value_columns():
    metric = RetrievalItem(
        id="metric:sales_amount",
        item_type="metric",
        source="metric_info",
        retriever="elasticsearch",
        score=1,
        rank=1,
        payload={"relevant_columns": ["fact_order.order_amount"]},
    )
    field_value = RetrievalItem(
        id="value:dim_region.region_name:华东",
        item_type="field_value",
        source="field_value",
        retriever="elasticsearch",
        score=1,
        rank=1,
        payload={"column_id": "dim_region.region_name", "value": "华东"},
    )
    columns = [
        _column("dim_product.brand", score=100),
        _column("fact_order.order_amount", score=1),
        _column("dim_region.region_name", score=1),
    ]

    result = filter_table_items(
        keywords=["销售额", "华东"],
        metrics=[metric],
        columns=columns,
        field_values=[field_value],
    )

    assert "column:fact_order.order_amount" in {item.id for item in result}
    assert "column:dim_region.region_name" in {item.id for item in result}
