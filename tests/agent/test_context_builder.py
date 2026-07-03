from app.agent.context_builder import build_extra_context, infer_metric_expression
from app.agent.retrieval import MergedRetrievalResult, RetrievalItem


def _metric() -> RetrievalItem:
    return RetrievalItem(
        id="metric:sales_amount",
        item_type="metric",
        source="metric_info",
        retriever="elasticsearch",
        score=1,
        rank=1,
        payload={
            "metric_id": "sales_amount",
            "metric_name": "销售额",
            "description": "订单金额求和",
            "relevant_columns": ["fact_order.order_amount"],
        },
    )


def _column(column_id: str) -> RetrievalItem:
    return RetrievalItem(
        id=f"column:{column_id}",
        item_type="column",
        source="field_info",
        retriever="elasticsearch",
        score=1,
        rank=1,
        payload={"column_id": column_id},
    )


def test_infer_metric_expression():
    assert infer_metric_expression("订单金额求和", ["fact_order.order_amount"]) == (
        "SUM(fact_order.order_amount)"
    )
    assert infer_metric_expression("订单编号计数", ["fact_order.order_id"]) == (
        "COUNT(fact_order.order_id)"
    )
    assert infer_metric_expression(
        "销售额除以订单量",
        ["fact_order.order_amount", "fact_order.order_id"],
    ) == "DERIVED_METRIC"


def test_build_extra_context_generates_policy_metric_where_and_join_hint():
    field_value = RetrievalItem(
        id="value:dim_region.region_name:华东",
        item_type="field_value",
        source="field_value",
        retriever="elasticsearch",
        score=1,
        rank=1,
        payload={
            "column_id": "dim_region.region_name",
            "table_id": "dim_region",
            "value": "华东",
        },
    )
    state = {
        "filtered_metric_results": [_metric()],
        "filtered_table_results": [
            _column("fact_order.order_amount"),
            _column("fact_order.region_id"),
            _column("dim_region.region_id"),
            _column("dim_region.region_name"),
        ],
        "merged_retrieval_results": MergedRetrievalResult(
            metrics=[],
            columns=[],
            field_values=[field_value],
            tables=[],
            all_items=[],
        ),
    }

    contexts = build_extra_context(state)

    assert contexts[0] == {
        "type": "sql_policy",
        "dialect": "mysql",
        "allowed_statement": "select_only",
        "default_limit": 100,
    }
    assert {
        "type": "metric_context",
        "metric_id": "sales_amount",
        "metric_name": "销售额",
        "description": "订单金额求和",
        "relevant_columns": ["fact_order.order_amount"],
        "suggested_expression": "SUM(fact_order.order_amount)",
    } in contexts
    assert {
        "type": "where_candidate",
        "column_id": "dim_region.region_name",
        "operator": "=",
        "value": "华东",
    } in contexts
    assert {
        "type": "join_hint",
        "left_table": "fact_order",
        "left_column": "region_id",
        "right_table": "dim_region",
        "right_column": "region_id",
    } in contexts
