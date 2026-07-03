from typing import Protocol

from app.client.elasticsearch_client import get_elasticsearch_client
from app.client.mysql_client import get_mysql_session_factory
from app.repositories.warehouse_metric_search_repository import (
    WarehouseMetricSearchRepository,
)
from app.schemas.metadata import (
    WarehouseMetricFullTextSyncResult,
    WarehouseMetricSearchDocument,
)


WAREHOUSE_METRIC_INDEX = "warehouse_metrics"


class WarehouseMetricDocumentReader(Protocol):
    def list_documents(self) -> list[WarehouseMetricSearchDocument]:
        pass


class WarehouseMetricFullTextWriter(Protocol):
    def ensure_index(self) -> None:
        pass

    def upsert_documents(self, documents: list[WarehouseMetricSearchDocument]) -> None:
        pass


class ElasticsearchWarehouseMetricWriter:
    def __init__(
        self,
        elasticsearch_client,
        index_name: str = WAREHOUSE_METRIC_INDEX,
    ) -> None:
        self._elasticsearch_client = elasticsearch_client
        self._index_name = index_name

    def ensure_index(self) -> None:
        if self._elasticsearch_client.indices.exists(index=self._index_name):
            return

        self._elasticsearch_client.indices.create(
            index=self._index_name,
            mappings={
                "properties": {
                    "metric_id": {"type": "keyword"},
                    "metric_name": {
                        "type": "text",
                        "analyzer": "ik_max_word",
                        "search_analyzer": "ik_smart",
                        "fields": {"keyword": {"type": "keyword"}},
                    },
                    "description": {
                        "type": "text",
                        "analyzer": "ik_max_word",
                        "search_analyzer": "ik_smart",
                    },
                    "alias": {
                        "type": "text",
                        "analyzer": "ik_max_word",
                        "search_analyzer": "ik_smart",
                        "fields": {"keyword": {"type": "keyword"}},
                    },
                    "relevant_columns": {"type": "keyword"},
                    "text": {
                        "type": "text",
                        "analyzer": "ik_max_word",
                        "search_analyzer": "ik_smart",
                    },
                }
            },
        )

    def upsert_documents(self, documents: list[WarehouseMetricSearchDocument]) -> None:
        for document in documents:
            self._elasticsearch_client.index(
                index=self._index_name,
                id=document.id,
                document=document.body,
            )

        if documents:
            self._elasticsearch_client.indices.refresh(index=self._index_name)


class WarehouseMetricFullTextIndexService:
    def __init__(
        self,
        reader: WarehouseMetricDocumentReader,
        writer: WarehouseMetricFullTextWriter,
    ) -> None:
        self._reader = reader
        self._writer = writer

    def sync(self) -> WarehouseMetricFullTextSyncResult:
        documents = self._reader.list_documents()
        self._writer.ensure_index()
        self._writer.upsert_documents(documents)
        return WarehouseMetricFullTextSyncResult(metric_count=len(documents))


def sync_warehouse_metric_fulltext_index() -> WarehouseMetricFullTextSyncResult:
    metadata_session_factory = get_mysql_session_factory("metadata")

    with metadata_session_factory() as session:
        service = WarehouseMetricFullTextIndexService(
            reader=WarehouseMetricSearchRepository(session),
            writer=ElasticsearchWarehouseMetricWriter(get_elasticsearch_client()),
        )
        return service.sync()
