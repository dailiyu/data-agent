from app.schemas.metadata import WarehouseFieldSearchDocument
from app.services.warehouse_field_fulltext_index_service import (
    ElasticsearchWarehouseFieldWriter,
    WarehouseFieldFullTextIndexService,
)


class FakeFieldReader:
    def list_documents(self) -> list[WarehouseFieldSearchDocument]:
        return [
            WarehouseFieldSearchDocument(
                id="fact_order.order_amount",
                text="字段名: order_amount",
                body={
                    "column_id": "fact_order.order_amount",
                    "column_name": "order_amount",
                    "text": "字段名: order_amount",
                },
            )
        ]


class FakeFieldWriter:
    def __init__(self) -> None:
        self.index_ensured = False
        self.documents: list[WarehouseFieldSearchDocument] = []

    def ensure_index(self) -> None:
        self.index_ensured = True

    def upsert_documents(self, documents: list[WarehouseFieldSearchDocument]) -> None:
        self.documents = documents


class FakeIndices:
    def __init__(self, exists: bool) -> None:
        self._exists = exists
        self.created = False
        self.create_kwargs = {}
        self.refreshed_index = ""

    def exists(self, *, index: str) -> bool:
        return self._exists

    def create(self, **kwargs) -> None:
        self.created = True
        self.create_kwargs = kwargs

    def refresh(self, *, index: str) -> None:
        self.refreshed_index = index


class FakeElasticsearchClient:
    def __init__(self, index_exists: bool = False) -> None:
        self.indices = FakeIndices(index_exists)
        self.index_calls = []

    def index(self, **kwargs) -> None:
        self.index_calls.append(kwargs)


def test_fulltext_index_service_syncs_documents():
    writer = FakeFieldWriter()
    service = WarehouseFieldFullTextIndexService(
        reader=FakeFieldReader(),
        writer=writer,
    )

    result = service.sync()

    assert result.field_count == 1
    assert writer.index_ensured is True
    assert writer.documents[0].id == "fact_order.order_amount"


def test_elasticsearch_writer_creates_index_and_upserts_documents():
    elasticsearch_client = FakeElasticsearchClient(index_exists=False)
    writer = ElasticsearchWarehouseFieldWriter(
        elasticsearch_client=elasticsearch_client,
        index_name="warehouse_fields",
    )
    document = WarehouseFieldSearchDocument(
        id="fact_order.order_amount",
        text="字段名: order_amount",
        body={
            "column_id": "fact_order.order_amount",
            "column_name": "order_amount",
            "text": "字段名: order_amount",
        },
    )

    writer.ensure_index()
    writer.upsert_documents([document])

    assert elasticsearch_client.indices.created is True
    assert elasticsearch_client.indices.create_kwargs["index"] == "warehouse_fields"
    assert (
        elasticsearch_client.indices.create_kwargs["mappings"]["properties"]["text"][
            "analyzer"
        ]
        == "ik_max_word"
    )
    assert elasticsearch_client.index_calls == [
        {
            "index": "warehouse_fields",
            "id": "fact_order.order_amount",
            "document": document.body,
        }
    ]
    assert elasticsearch_client.indices.refreshed_index == "warehouse_fields"


def test_elasticsearch_writer_skips_create_when_index_exists():
    elasticsearch_client = FakeElasticsearchClient(index_exists=True)
    writer = ElasticsearchWarehouseFieldWriter(elasticsearch_client)

    writer.ensure_index()

    assert elasticsearch_client.indices.created is False
