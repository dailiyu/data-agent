from app.schemas.metadata import MetadataKnowledgeBaseRebuildResult
from app.services.metadata_sync_service import sync_metadata_from_warehouse
from app.services.metadata_vector_index_service import sync_metadata_vector_index
from app.services.metric_sync_service import sync_sales_metrics
from app.services.warehouse_field_fulltext_index_service import (
    sync_warehouse_field_fulltext_index,
)
from app.services.warehouse_field_value_fulltext_index_service import (
    sync_warehouse_field_value_fulltext_index,
)
from app.services.warehouse_metric_fulltext_index_service import (
    sync_warehouse_metric_fulltext_index,
)


def rebuild_metadata_knowledge_base() -> MetadataKnowledgeBaseRebuildResult:
    metadata_result = sync_metadata_from_warehouse()
    metric_result = sync_sales_metrics()
    vector_result = sync_metadata_vector_index()
    field_result = sync_warehouse_field_fulltext_index()
    field_value_result = sync_warehouse_field_value_fulltext_index()
    metric_index_result = sync_warehouse_metric_fulltext_index()

    return MetadataKnowledgeBaseRebuildResult(
        table_count=metadata_result.table_count,
        column_count=metadata_result.column_count,
        metric_count=metric_result.metric_count,
        relation_count=metric_result.relation_count,
        vector_total_count=vector_result.total_count,
        field_index_count=field_result.field_count,
        field_value_count=field_value_result.value_count,
        metric_index_count=metric_index_result.metric_count,
    )
