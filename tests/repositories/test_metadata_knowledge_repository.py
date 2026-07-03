from app.models.metadata import ColumnInfo, MetricInfo, TableInfo
from app.repositories.metadata_knowledge_repository import (
    _build_column_document,
    _build_metric_document,
    _build_table_document,
)


def test_build_table_document():
    table = TableInfo(
        id="fact_order",
        name="fact_order",
        role="fact",
        description="订单事实表",
    )

    document = _build_table_document(table)

    assert document.id == "table:fact_order"
    assert document.doc_type == "table"
    assert "表名: fact_order" in document.text
    assert "表角色: fact" in document.text
    assert document.payload == {
        "doc_type": "table",
        "table_id": "fact_order",
        "table_name": "fact_order",
        "table_role": "fact",
        "description": "订单事实表",
    }


def test_build_column_document():
    column = ColumnInfo(
        id="fact_order.order_amount",
        name="order_amount",
        type="float",
        role="measure",
        examples=[],
        description="订单金额",
        alias=[],
        table_id="fact_order",
    )

    document = _build_column_document(column)

    assert document.id == "column:fact_order.order_amount"
    assert document.doc_type == "column"
    assert "所属表: fact_order" in document.text
    assert "字段名: order_amount" in document.text
    assert "字段角色: measure" in document.text
    assert document.payload == {
        "doc_type": "column",
        "table_id": "fact_order",
        "column_id": "fact_order.order_amount",
        "column_name": "order_amount",
        "column_type": "float",
        "column_role": "measure",
        "description": "订单金额",
    }


def test_build_metric_document():
    metric = MetricInfo(
        id="sales_amount",
        name="销售额",
        description="订单金额求和",
        relevant_columns=["fact_order.order_amount"],
        alias=["成交金额", "GMV"],
    )

    document = _build_metric_document(metric)

    assert document.id == "metric:sales_amount"
    assert document.doc_type == "metric"
    assert "指标名: 销售额" in document.text
    assert "关联字段: fact_order.order_amount" in document.text
    assert document.payload == {
        "doc_type": "metric",
        "metric_id": "sales_amount",
        "metric_name": "销售额",
        "description": "订单金额求和",
        "alias": ["成交金额", "GMV"],
        "relevant_columns": ["fact_order.order_amount"],
    }
