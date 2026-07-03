from app.models.metadata import ColumnInfo
from app.repositories.warehouse_field_search_repository import (
    _build_field_search_document,
)


def test_build_field_search_document():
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

    document = _build_field_search_document(column)

    assert document.id == "fact_order.order_amount"
    assert "所属表: fact_order" in document.text
    assert "字段名: order_amount" in document.text
    assert "字段角色: measure" in document.text
    assert document.body == {
        "column_id": "fact_order.order_amount",
        "column_name": "order_amount",
        "column_type": "float",
        "column_role": "measure",
        "table_id": "fact_order",
        "description": "订单金额",
        "text": document.text,
    }
