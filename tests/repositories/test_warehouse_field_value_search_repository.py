from app.models.metadata import ColumnInfo
from app.repositories.warehouse_field_value_search_repository import (
    INDEXABLE_COLUMN_ROLES,
    _build_field_value_search_document,
)


def test_indexable_column_roles_only_include_dimension():
    assert INDEXABLE_COLUMN_ROLES == {"dimension"}


def test_build_field_value_search_document():
    column = ColumnInfo(
        id="dim_product.brand",
        name="brand",
        type="varchar(50)",
        role="dimension",
        examples=[],
        description="",
        alias=[],
        table_id="dim_product",
    )

    document = _build_field_value_search_document(column, "苹果")

    assert document.id == "dim_product.brand:苹果"
    assert "字段取值: 苹果" in document.text
    assert "所属表: dim_product" in document.text
    assert "字段名: brand" in document.text
    assert document.body == {
        "value": "苹果",
        "column_id": "dim_product.brand",
        "column_name": "brand",
        "column_type": "varchar(50)",
        "column_role": "dimension",
        "table_id": "dim_product",
        "text": document.text,
    }
