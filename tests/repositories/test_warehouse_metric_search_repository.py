from app.models.metadata import MetricInfo
from app.repositories.warehouse_metric_search_repository import (
    _build_metric_search_document,
)


def test_build_metric_search_document():
    metric = MetricInfo(
        id="sales_amount",
        name="销售额",
        description="订单金额求和",
        relevant_columns=["fact_order.order_amount"],
        alias=["成交金额", "GMV"],
    )

    document = _build_metric_search_document(metric)

    assert document.id == "sales_amount"
    assert "指标名: 销售额" in document.text
    assert "指标别名: 成交金额, GMV" in document.text
    assert document.body == {
        "metric_id": "sales_amount",
        "metric_name": "销售额",
        "description": "订单金额求和",
        "alias": ["成交金额", "GMV"],
        "relevant_columns": ["fact_order.order_amount"],
        "text": document.text,
    }
