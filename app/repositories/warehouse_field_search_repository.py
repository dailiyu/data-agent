from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.metadata import ColumnInfo
from app.schemas.metadata import WarehouseFieldSearchDocument


class WarehouseFieldSearchRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_documents(self) -> list[WarehouseFieldSearchDocument]:
        columns = self._session.scalars(select(ColumnInfo).order_by(ColumnInfo.id)).all()
        return [_build_field_search_document(column) for column in columns]


def _build_field_search_document(column: ColumnInfo) -> WarehouseFieldSearchDocument:
    description = column.description or ""
    text = (
        f"所属表: {column.table_id or ''}\n"
        f"字段名: {column.name or ''}\n"
        f"字段ID: {column.id}\n"
        f"字段类型: {column.type or ''}\n"
        f"字段角色: {column.role or ''}\n"
        f"字段描述: {description}"
    )

    return WarehouseFieldSearchDocument(
        id=column.id,
        text=text,
        body={
            "column_id": column.id,
            "column_name": column.name,
            "column_type": column.type,
            "column_role": column.role,
            "table_id": column.table_id,
            "description": description,
            "text": text,
        },
    )
