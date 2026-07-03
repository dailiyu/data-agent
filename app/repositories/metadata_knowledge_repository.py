from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.metadata import ColumnInfo, MetricInfo, TableInfo
from app.schemas.metadata import MetadataVectorDocument


class MetadataKnowledgeRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_documents(self) -> list[MetadataVectorDocument]:
        table_documents = self.list_table_documents()
        column_documents = self.list_column_documents()
        metric_documents = self.list_metric_documents()
        return table_documents + column_documents + metric_documents

    def list_table_documents(self) -> list[MetadataVectorDocument]:
        tables = self._session.scalars(select(TableInfo).order_by(TableInfo.id)).all()
        return [_build_table_document(table) for table in tables]

    def list_column_documents(self) -> list[MetadataVectorDocument]:
        columns = self._session.scalars(select(ColumnInfo).order_by(ColumnInfo.id)).all()
        return [_build_column_document(column) for column in columns]

    def list_metric_documents(self) -> list[MetadataVectorDocument]:
        metrics = self._session.scalars(select(MetricInfo).order_by(MetricInfo.id)).all()
        return [_build_metric_document(metric) for metric in metrics]


def _build_table_document(table: TableInfo) -> MetadataVectorDocument:
    description = table.description or ""
    text = (
        f"表名: {table.name or table.id}\n"
        f"表ID: {table.id}\n"
        f"表角色: {table.role or ''}\n"
        f"表描述: {description}"
    )

    return MetadataVectorDocument(
        id=f"table:{table.id}",
        doc_type="table",
        text=text,
        payload={
            "doc_type": "table",
            "table_id": table.id,
            "table_name": table.name,
            "table_role": table.role,
            "description": description,
        },
    )


def _build_column_document(column: ColumnInfo) -> MetadataVectorDocument:
    description = column.description or ""
    text = (
        f"所属表: {column.table_id or ''}\n"
        f"字段名: {column.name or ''}\n"
        f"字段ID: {column.id}\n"
        f"字段类型: {column.type or ''}\n"
        f"字段角色: {column.role or ''}\n"
        f"字段描述: {description}"
    )

    return MetadataVectorDocument(
        id=f"column:{column.id}",
        doc_type="column",
        text=text,
        payload={
            "doc_type": "column",
            "table_id": column.table_id,
            "column_id": column.id,
            "column_name": column.name,
            "column_type": column.type,
            "column_role": column.role,
            "description": description,
        },
    )


def _build_metric_document(metric: MetricInfo) -> MetadataVectorDocument:
    description = metric.description or ""
    aliases = metric.alias or []
    relevant_columns = metric.relevant_columns or []
    text = (
        f"指标名: {metric.name or ''}\n"
        f"指标ID: {metric.id}\n"
        f"指标描述: {description}\n"
        f"指标别名: {', '.join(aliases)}\n"
        f"关联字段: {', '.join(relevant_columns)}"
    )

    return MetadataVectorDocument(
        id=f"metric:{metric.id}",
        doc_type="metric",
        text=text,
        payload={
            "doc_type": "metric",
            "metric_id": metric.id,
            "metric_name": metric.name,
            "description": description,
            "alias": aliases,
            "relevant_columns": relevant_columns,
        },
    )
