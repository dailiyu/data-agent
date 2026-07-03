from typing import Protocol

from app.client.elasticsearch_client import get_elasticsearch_client
from app.client.mysql_client import get_mysql_session_factory
from app.repositories.warehouse_field_value_search_repository import (
    WarehouseFieldValueSearchRepository,
)
from app.schemas.metadata import (
    WarehouseFieldValueFullTextSyncResult,
    WarehouseFieldValueSearchDocument,
)


WAREHOUSE_FIELD_VALUE_INDEX = "warehouse_field_values"


class WarehouseFieldValueDocumentReader(Protocol):
    def list_documents(self) -> list[WarehouseFieldValueSearchDocument]:
        pass


class WarehouseFieldValueFullTextWriter(Protocol):
    def ensure_index(self) -> None:
        pass

    def upsert_documents(
        self,
        documents: list[WarehouseFieldValueSearchDocument],
    ) -> None:
        pass


class ElasticsearchWarehouseFieldValueWriter:
    def __init__(
        self,
        elasticsearch_client,
        index_name: str = WAREHOUSE_FIELD_VALUE_INDEX,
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
                    "value": {
                        "type": "text",
                        "analyzer": "ik_max_word",
                        "search_analyzer": "ik_smart",
                        "fields": {"keyword": {"type": "keyword"}},
                    },
                    "column_id": {"type": "keyword"},
                    "column_name": {"type": "keyword"},
                    "column_type": {"type": "keyword"},
                    "column_role": {"type": "keyword"},
                    "table_id": {"type": "keyword"},
                    "text": {
                        "type": "text",
                        "analyzer": "ik_max_word",
                        "search_analyzer": "ik_smart",
                    },
                }
            },
        )

    def upsert_documents(
        self,
        documents: list[WarehouseFieldValueSearchDocument],
    ) -> None:
        for document in documents:
            self._elasticsearch_client.index(
                index=self._index_name,
                id=document.id,
                document=document.body,
            )

        if documents:
            self._elasticsearch_client.indices.refresh(index=self._index_name)


class WarehouseFieldValueFullTextIndexService:
    def __init__(
        self,
        reader: WarehouseFieldValueDocumentReader,
        writer: WarehouseFieldValueFullTextWriter,
    ) -> None:
        self._reader = reader
        self._writer = writer

    def sync(self) -> WarehouseFieldValueFullTextSyncResult:
        documents = self._reader.list_documents()
        field_count = len({document.body["column_id"] for document in documents})

        self._writer.ensure_index()
        self._writer.upsert_documents(documents)

        return WarehouseFieldValueFullTextSyncResult(
            field_count=field_count,
            value_count=len(documents),
        )


def sync_warehouse_field_value_fulltext_index() -> WarehouseFieldValueFullTextSyncResult:
    metadata_session_factory = get_mysql_session_factory("metadata")
    warehouse_session_factory = get_mysql_session_factory("warehouse")

    with metadata_session_factory() as metadata_session:
        with warehouse_session_factory() as warehouse_session:
            service = WarehouseFieldValueFullTextIndexService(
                reader=WarehouseFieldValueSearchRepository(
                    metadata_session=metadata_session,
                    warehouse_session=warehouse_session,
                ),
                writer=ElasticsearchWarehouseFieldValueWriter(
                    get_elasticsearch_client()
                ),
            )
            return service.sync()
