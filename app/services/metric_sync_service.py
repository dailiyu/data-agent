from typing import Protocol

from app.client.mysql_client import get_mysql_session_factory
from app.repositories.metadata_repository import MetadataRepository
from app.schemas.metadata import ColumnMetricRelation, MetricMetadata, MetricSyncResult


SALES_METRICS = [
    MetricMetadata(
        id="sales_amount",
        name="销售额",
        description="订单金额求和",
        relevant_columns=["fact_order.order_amount"],
        alias=["成交金额", "销售金额", "GMV"],
    ),
    MetricMetadata(
        id="order_count",
        name="订单量",
        description="订单编号计数",
        relevant_columns=["fact_order.order_id"],
        alias=["订单数", "成交订单数"],
    ),
    MetricMetadata(
        id="sales_quantity",
        name="销售件数",
        description="订单商品数量求和",
        relevant_columns=["fact_order.order_quantity"],
        alias=["销量", "销售数量"],
    ),
    MetricMetadata(
        id="avg_order_amount",
        name="客单价",
        description="销售额除以订单量",
        relevant_columns=["fact_order.order_amount", "fact_order.order_id"],
        alias=["平均订单金额", "平均客单价"],
    ),
]


class MetricWriter(Protocol):
    def upsert_metrics(self, metrics: list[MetricMetadata]) -> None:
        pass

    def upsert_column_metric_relations(
        self,
        relations: list[ColumnMetricRelation],
    ) -> None:
        pass

    def commit(self) -> None:
        pass


class MetricSyncService:
    def __init__(
        self,
        writer: MetricWriter,
        metrics: list[MetricMetadata] = SALES_METRICS,
    ) -> None:
        self._writer = writer
        self._metrics = metrics

    def sync(self) -> MetricSyncResult:
        relations = build_column_metric_relations(self._metrics)

        self._writer.upsert_metrics(self._metrics)
        self._writer.upsert_column_metric_relations(relations)
        self._writer.commit()

        return MetricSyncResult(
            metric_count=len(self._metrics),
            relation_count=len(relations),
        )


def build_column_metric_relations(
    metrics: list[MetricMetadata],
) -> list[ColumnMetricRelation]:
    relations = [
        ColumnMetricRelation(column_id=column_id, metric_id=metric.id)
        for metric in metrics
        for column_id in metric.relevant_columns
    ]
    return list({(item.column_id, item.metric_id): item for item in relations}.values())


def sync_sales_metrics() -> MetricSyncResult:
    metadata_session_factory = get_mysql_session_factory("metadata")

    with metadata_session_factory() as session:
        service = MetricSyncService(writer=MetadataRepository(session))
        return service.sync()
