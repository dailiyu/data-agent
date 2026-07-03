from app.schemas.metadata import ColumnMetricRelation, MetricMetadata
from app.services.metric_sync_service import (
    SALES_METRICS,
    MetricSyncService,
    build_column_metric_relations,
)


class FakeMetricWriter:
    def __init__(self) -> None:
        self.metrics: list[MetricMetadata] = []
        self.relations: list[ColumnMetricRelation] = []
        self.committed = False

    def upsert_metrics(self, metrics: list[MetricMetadata]) -> None:
        self.metrics = metrics

    def upsert_column_metric_relations(
        self,
        relations: list[ColumnMetricRelation],
    ) -> None:
        self.relations = relations

    def commit(self) -> None:
        self.committed = True


def test_sales_metrics_definitions():
    metric_ids = [metric.id for metric in SALES_METRICS]

    assert metric_ids == [
        "sales_amount",
        "order_count",
        "sales_quantity",
        "avg_order_amount",
    ]
    assert SALES_METRICS[0].name == "销售额"
    assert SALES_METRICS[0].relevant_columns == ["fact_order.order_amount"]


def test_build_column_metric_relations():
    relations = build_column_metric_relations(SALES_METRICS)

    assert ColumnMetricRelation(
        column_id="fact_order.order_amount",
        metric_id="sales_amount",
    ) in relations
    assert ColumnMetricRelation(
        column_id="fact_order.order_id",
        metric_id="avg_order_amount",
    ) in relations
    assert len(relations) == 5


def test_metric_sync_service_syncs_metrics_and_relations():
    writer = FakeMetricWriter()
    service = MetricSyncService(writer=writer)

    result = service.sync()

    assert result.metric_count == 4
    assert result.relation_count == 5
    assert [metric.id for metric in writer.metrics] == [
        "sales_amount",
        "order_count",
        "sales_quantity",
        "avg_order_amount",
    ]
    assert writer.committed is True
