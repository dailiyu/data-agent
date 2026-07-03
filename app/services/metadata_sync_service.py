from typing import Protocol

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.client.mysql_client import get_mysql_session_factory
from app.repositories.metadata_repository import MetadataRepository
from app.schemas.metadata import ColumnMetadata, MetadataSyncResult, TableMetadata


NUMERIC_DATA_TYPES = {
    "bigint",
    "decimal",
    "double",
    "float",
    "int",
    "integer",
    "mediumint",
    "numeric",
    "real",
    "smallint",
    "tinyint",
}


class MetadataReader(Protocol):
    def list_tables(self) -> list[TableMetadata]:
        pass

    def list_columns(self) -> list[ColumnMetadata]:
        pass


class MetadataWriter(Protocol):
    def upsert_tables(self, tables: list[TableMetadata]) -> None:
        pass

    def upsert_columns(self, columns: list[ColumnMetadata]) -> None:
        pass

    def commit(self) -> None:
        pass


class WarehouseMetadataReader:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_tables(self) -> list[TableMetadata]:
        rows = self._session.execute(
            text(
                """
                SELECT table_name, COALESCE(table_comment, '') AS table_comment
                FROM information_schema.tables
                WHERE table_schema = DATABASE()
                  AND table_type = 'BASE TABLE'
                ORDER BY table_name
                """
            )
        ).mappings()

        return [
            TableMetadata(
                id=_row_value(row, "table_name"),
                name=_row_value(row, "table_name"),
                role=infer_table_role(_row_value(row, "table_name")),
                description=_row_value(row, "table_comment") or "",
            )
            for row in rows
        ]

    def list_columns(self) -> list[ColumnMetadata]:
        rows = self._session.execute(
            text(
                """
                SELECT
                    table_name,
                    column_name,
                    column_type,
                    data_type,
                    column_key,
                    COALESCE(column_comment, '') AS column_comment
                FROM information_schema.columns
                WHERE table_schema = DATABASE()
                ORDER BY table_name, ordinal_position
                """
            )
        ).mappings()

        return [
            ColumnMetadata(
                id=f"{_row_value(row, 'table_name')}.{_row_value(row, 'column_name')}",
                name=_row_value(row, "column_name"),
                type=_row_value(row, "column_type"),
                role=infer_column_role(
                    name=_row_value(row, "column_name"),
                    data_type=_row_value(row, "data_type"),
                    is_primary_key=_row_value(row, "column_key") == "PRI",
                ),
                examples=[],
                description=_row_value(row, "column_comment") or "",
                alias=[],
                table_id=_row_value(row, "table_name"),
            )
            for row in rows
        ]


class MetadataSyncService:
    def __init__(self, reader: MetadataReader, writer: MetadataWriter) -> None:
        self._reader = reader
        self._writer = writer

    def sync(self) -> MetadataSyncResult:
        tables = _deduplicate_tables(self._reader.list_tables())
        columns = _deduplicate_columns(self._reader.list_columns())

        self._writer.upsert_tables(tables)
        self._writer.upsert_columns(columns)
        self._writer.commit()

        return MetadataSyncResult(
            table_count=len(tables),
            column_count=len(columns),
        )


def infer_table_role(table_name: str) -> str:
    if table_name.startswith("fact_"):
        return "fact"
    if table_name.startswith("dim_"):
        return "dim"
    return "unknown"


def infer_column_role(name: str, data_type: str, is_primary_key: bool) -> str:
    if is_primary_key:
        return "primary_key"
    if name.endswith("_id"):
        return "foreign_key"
    if data_type.lower() in NUMERIC_DATA_TYPES:
        return "measure"
    return "dimension"


def sync_metadata_from_warehouse() -> MetadataSyncResult:
    warehouse_session_factory = get_mysql_session_factory("warehouse")
    metadata_session_factory = get_mysql_session_factory("metadata")

    with warehouse_session_factory() as warehouse_session:
        with metadata_session_factory() as metadata_session:
            service = MetadataSyncService(
                reader=WarehouseMetadataReader(warehouse_session),
                writer=MetadataRepository(metadata_session),
            )
            return service.sync()


def _deduplicate_tables(tables: list[TableMetadata]) -> list[TableMetadata]:
    return list({table.id: table for table in tables}.values())


def _deduplicate_columns(columns: list[ColumnMetadata]) -> list[ColumnMetadata]:
    return list({column.id: column for column in columns}.values())


def _row_value(row, key: str):
    if key in row:
        return row[key]

    upper_key = key.upper()
    if upper_key in row:
        return row[upper_key]

    raise KeyError(key)
