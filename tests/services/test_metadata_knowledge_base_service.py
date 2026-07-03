from app.schemas.metadata import (
    MetadataSyncResult,
    MetadataVectorSyncResult,
    MetricSyncResult,
    WarehouseFieldFullTextSyncResult,
    WarehouseFieldValueFullTextSyncResult,
    WarehouseMetricFullTextSyncResult,
)


def test_rebuild_metadata_knowledge_base_calls_steps_in_order(monkeypatch):
    calls = []

    monkeypatch.setattr(
        "app.services.metadata_knowledge_base_service.sync_metadata_from_warehouse",
        lambda: calls.append("metadata") or MetadataSyncResult(5, 24),
    )
    monkeypatch.setattr(
        "app.services.metadata_knowledge_base_service.sync_sales_metrics",
        lambda: calls.append("metrics") or MetricSyncResult(4, 5),
    )
    monkeypatch.setattr(
        "app.services.metadata_knowledge_base_service.sync_metadata_vector_index",
        lambda: calls.append("vectors") or MetadataVectorSyncResult(5, 24, 33, 4),
    )
    monkeypatch.setattr(
        "app.services.metadata_knowledge_base_service.sync_warehouse_field_fulltext_index",
        lambda: calls.append("fields") or WarehouseFieldFullTextSyncResult(24),
    )
    monkeypatch.setattr(
        "app.services.metadata_knowledge_base_service.sync_warehouse_field_value_fulltext_index",
        lambda: calls.append("values")
        or WarehouseFieldValueFullTextSyncResult(10, 75),
    )
    monkeypatch.setattr(
        "app.services.metadata_knowledge_base_service.sync_warehouse_metric_fulltext_index",
        lambda: calls.append("metric_index")
        or WarehouseMetricFullTextSyncResult(4),
    )

    from app.services.metadata_knowledge_base_service import (
        rebuild_metadata_knowledge_base,
    )

    result = rebuild_metadata_knowledge_base()

    assert calls == [
        "metadata",
        "metrics",
        "vectors",
        "fields",
        "values",
        "metric_index",
    ]
    assert result.metric_count == 4
    assert result.relation_count == 5
    assert result.vector_total_count == 33
    assert result.metric_index_count == 4
