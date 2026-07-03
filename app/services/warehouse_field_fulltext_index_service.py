from typing import Protocol

from app.client.elasticsearch_client import get_elasticsearch_client
from app.client.mysql_client import get_mysql_session_factory
from app.repositories.warehouse_field_search_repository import (
    WarehouseFieldSearchRepository,
)
from app.schemas.metadata import (
    WarehouseFieldFullTextSyncResult,
    WarehouseFieldSearchDocument,
)


WAREHOUSE_FIELD_INDEX = "warehouse_fields"


class WarehouseFieldDocumentReader(Protocol):
    def list_documents(self) -> list[WarehouseFieldSearchDocument]:
        pass


class WarehouseFieldFullTextWriter(Protocol):
    def ensure_index(self) -> None:
        pass

    def upsert_documents(self, documents: list[WarehouseFieldSearchDocument]) -> None:
        pass


class ElasticsearchWarehouseFieldWriter:
    def __init__(
        self,
        elasticsearch_client,
        index_name: str = WAREHOUSE_FIELD_INDEX,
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
                    "column_id": {"type": "keyword"},
                    "column_name": {
                        "type": "text",
                        "analyzer": "ik_max_word",
                        "search_analyzer": "ik_smart",
                        "fields": {"keyword": {"type": "keyword"}},
                    },
                    "column_type": {"type": "keyword"},
                    "column_role": {"type": "keyword"},
                    "table_id": {"type": "keyword"},
                    "description": {
                        "type": "text",
                        "analyzer": "ik_max_word",
                        "search_analyzer": "ik_smart",
                    },
                    "text": {
                        "type": "text",
                        "analyzer": "ik_max_word",
                        "search_analyzer": "ik_smart",
                    },
                }
            },
        )

    def upsert_documents(self, documents: list[WarehouseFieldSearchDocument]) -> None:
        for document in documents:
            self._elasticsearch_client.index(
                index=self._index_name,
                id=document.id,
                document=document.body,
            )

        if documents:
            self._elasticsearch_client.indices.refresh(index=self._index_name)


class WarehouseFieldFullTextIndexService:
    def __init__(
        self,
        reader: WarehouseFieldDocumentReader,
        writer: WarehouseFieldFullTextWriter,
    ) -> None:
        self._reader = reader
        self._writer = writer

    def sync(self) -> WarehouseFieldFullTextSyncResult:
        documents = self._reader.list_documents()
        self._writer.ensure_index()
        self._writer.upsert_documents(documents)
        return WarehouseFieldFullTextSyncResult(field_count=len(documents))


def sync_warehouse_field_fulltext_index() -> WarehouseFieldFullTextSyncResult:
    metadata_session_factory = get_mysql_session_factory("metadata")

    with metadata_session_factory() as session:
        service = WarehouseFieldFullTextIndexService(
            reader=WarehouseFieldSearchRepository(session),
            writer=ElasticsearchWarehouseFieldWriter(get_elasticsearch_client()),
        )
        return service.sync()
