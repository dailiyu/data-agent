from app.schemas.metadata import ColumnMetadata, TableMetadata
from app.services.metadata_sync_service import (
    MetadataSyncService,
    infer_column_role,
    infer_table_role,
)


class FakeMetadataReader:
    def list_tables(self) -> list[TableMetadata]:
        return [
            TableMetadata(id="fact_order", name="fact_order", role="fact"),
            TableMetadata(id="dim_customer", name="dim_customer", role="dim"),
            TableMetadata(id="fact_order", name="fact_order", role="fact"),
        ]

    def list_columns(self) -> list[ColumnMetadata]:
        return [
            ColumnMetadata(
                id="fact_order.order_id",
                name="order_id",
                type="varchar(30)",
                role="primary_key",
                table_id="fact_order",
            ),
            ColumnMetadata(
                id="fact_order.order_amount",
                name="order_amount",
                type="float",
                role="measure",
                table_id="fact_order",
            ),
            ColumnMetadata(
                id="fact_order.order_amount",
                name="order_amount",
                type="float",
                role="measure",
                table_id="fact_order",
            ),
        ]


class FakeMetadataWriter:
    def __init__(self) -> None:
        self.tables: list[TableMetadata] = []
        self.columns: list[ColumnMetadata] = []
        self.committed = False

    def upsert_tables(self, tables: list[TableMetadata]) -> None:
        self.tables = tables

    def upsert_columns(self, columns: list[ColumnMetadata]) -> None:
        self.columns = columns

    def commit(self) -> None:
        self.committed = True


def test_infer_table_role():
    assert infer_table_role("fact_order") == "fact"
    assert infer_table_role("dim_customer") == "dim"
    assert infer_table_role("ods_order") == "unknown"


def test_infer_column_role():
    assert infer_column_role("order_id", "varchar", is_primary_key=True) == "primary_key"
    assert infer_column_role("customer_id", "varchar", is_primary_key=False) == "foreign_key"
    assert infer_column_role("order_amount", "float", is_primary_key=False) == "measure"
    assert infer_column_role("customer_name", "varchar", is_primary_key=False) == "dimension"


def test_metadata_sync_service_counts_and_deduplicates_items():
    writer = FakeMetadataWriter()
    service = MetadataSyncService(reader=FakeMetadataReader(), writer=writer)

    result = service.sync()

    assert result.table_count == 2
    assert result.column_count == 2
    assert [table.id for table in writer.tables] == ["fact_order", "dim_customer"]
    assert [column.id for column in writer.columns] == [
        "fact_order.order_id",
        "fact_order.order_amount",
    ]
    assert writer.committed is True
