from sqlalchemy import column, select, table
from sqlalchemy.orm import Session

from app.models.metadata import ColumnInfo
from app.schemas.metadata import WarehouseFieldValueSearchDocument


INDEXABLE_COLUMN_ROLES = {"dimension"}


class WarehouseFieldValueSearchRepository:
    def __init__(
        self,
        metadata_session: Session,
        warehouse_session: Session,
    ) -> None:
        self._metadata_session = metadata_session
        self._warehouse_session = warehouse_session

    def list_documents(self) -> list[WarehouseFieldValueSearchDocument]:
        columns = self._metadata_session.scalars(
            select(ColumnInfo)
            .where(ColumnInfo.role.in_(INDEXABLE_COLUMN_ROLES))
            .order_by(ColumnInfo.id)
        ).all()

        documents: list[WarehouseFieldValueSearchDocument] = []
        for metadata_column in columns:
            for value in self._list_distinct_values(metadata_column):
                documents.append(
                    _build_field_value_search_document(metadata_column, value)
                )

        return documents

    def _list_distinct_values(self, metadata_column: ColumnInfo) -> list[str]:
        if not metadata_column.table_id or not metadata_column.name:
            return []

        warehouse_table = table(metadata_column.table_id)
        warehouse_column = column(metadata_column.name)
        rows = self._warehouse_session.execute(
            select(warehouse_column)
            .select_from(warehouse_table)
            .where(warehouse_column.is_not(None))
            .distinct()
        )

        return [str(row[0]) for row in rows if str(row[0]).strip()]


def _build_field_value_search_document(
    column: ColumnInfo,
    value: str,
) -> WarehouseFieldValueSearchDocument:
    text = (
        f"字段取值: {value}\n"
        f"所属表: {column.table_id or ''}\n"
        f"字段名: {column.name or ''}\n"
        f"字段ID: {column.id}\n"
        f"字段类型: {column.type or ''}\n"
        f"字段角色: {column.role or ''}"
    )

    return WarehouseFieldValueSearchDocument(
        id=f"{column.id}:{value}",
        text=text,
        body={
            "value": value,
            "column_id": column.id,
            "column_name": column.name,
            "column_type": column.type,
            "column_role": column.role,
            "table_id": column.table_id,
            "text": text,
        },
    )
