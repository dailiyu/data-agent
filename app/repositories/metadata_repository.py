from sqlalchemy.orm import Session

from app.models.metadata import ColumnInfo, ColumnMetric, MetricInfo, TableInfo
from app.schemas.metadata import (
    ColumnMetadata,
    ColumnMetricRelation,
    MetricMetadata,
    TableMetadata,
)


class MetadataRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def upsert_tables(self, tables: list[TableMetadata]) -> None:
        for table in tables:
            self._session.merge(
                TableInfo(
                    id=table.id,
                    name=table.name,
                    role=table.role,
                    description=table.description,
                )
            )

    def upsert_columns(self, columns: list[ColumnMetadata]) -> None:
        for column in columns:
            self._session.merge(
                ColumnInfo(
                    id=column.id,
                    name=column.name,
                    type=column.type,
                    role=column.role,
                    examples=column.examples,
                    description=column.description,
                    alias=column.alias,
                    table_id=column.table_id,
                )
            )

    def upsert_metrics(self, metrics: list[MetricMetadata]) -> None:
        for metric in metrics:
            self._session.merge(
                MetricInfo(
                    id=metric.id,
                    name=metric.name,
                    description=metric.description,
                    relevant_columns=metric.relevant_columns,
                    alias=metric.alias,
                )
            )

    def upsert_column_metric_relations(
        self,
        relations: list[ColumnMetricRelation],
    ) -> None:
        for relation in relations:
            self._session.merge(
                ColumnMetric(
                    column_id=relation.column_id,
                    metric_id=relation.metric_id,
                )
            )

    def commit(self) -> None:
        self._session.commit()
