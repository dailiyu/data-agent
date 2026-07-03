from app.schemas.metadata import WarehouseFieldValueSearchDocument
from app.services.warehouse_field_value_fulltext_index_service import (
    ElasticsearchWarehouseFieldValueWriter,
    WarehouseFieldValueFullTextIndexService,
)


class FakeFieldValueReader:
    def list_documents(self) -> list[WarehouseFieldValueSearchDocument]:
        return [
            WarehouseFieldValueSearchDocument(
                id="dim_product.brand:苹果",
                text="字段取值: 苹果",
                body={
                    "value": "苹果",
                    "column_id": "dim_product.brand",
                    "column_name": "brand",
                    "table_id": "dim_product",
                    "text": "字段取值: 苹果",
                },
            ),
            WarehouseFieldValueSearchDocument(
                id="dim_product.category:手机数码",
                text="字段取值: 手机数码",
                body={
                    "value": "手机数码",
                    "column_id": "dim_product.category",
                    "column_name": "category",
                    "table_id": "dim_product",
                    "text": "字段取值: 手机数码",
                },
            ),
        ]


class FakeFieldValueWriter:
    def __init__(self) -> None:
        self.index_ensured = False
        self.documents: list[WarehouseFieldValueSearchDocument] = []

    def ensure_index(self) -> None:
        self.index_ensured = True

    def upsert_documents(
        self,
        documents: list[WarehouseFieldValueSearchDocument],
    ) -> None:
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


def test_field_value_fulltext_index_service_syncs_documents():
    writer = FakeFieldValueWriter()
    service = WarehouseFieldValueFullTextIndexService(
        reader=FakeFieldValueReader(),
        writer=writer,
    )

    result = service.sync()

    assert result.field_count == 2
    assert result.value_count == 2
    assert writer.index_ensured is True
    assert [document.id for document in writer.documents] == [
        "dim_product.brand:苹果",
        "dim_product.category:手机数码",
    ]


def test_elasticsearch_field_value_writer_creates_index_and_upserts_documents():
    elasticsearch_client = FakeElasticsearchClient(index_exists=False)
    writer = ElasticsearchWarehouseFieldValueWriter(
        elasticsearch_client=elasticsearch_client,
        index_name="warehouse_field_values",
    )
    document = WarehouseFieldValueSearchDocument(
        id="dim_product.brand:苹果",
        text="字段取值: 苹果",
        body={
            "value": "苹果",
            "column_id": "dim_product.brand",
            "text": "字段取值: 苹果",
        },
    )

    writer.ensure_index()
    writer.upsert_documents([document])

    assert elasticsearch_client.indices.created is True
    assert elasticsearch_client.indices.create_kwargs["index"] == "warehouse_field_values"
    assert (
        elasticsearch_client.indices.create_kwargs["mappings"]["properties"]["value"][
            "analyzer"
        ]
        == "ik_max_word"
    )
    assert elasticsearch_client.index_calls == [
        {
            "index": "warehouse_field_values",
            "id": "dim_product.brand:苹果",
            "document": document.body,
        }
    ]
    assert elasticsearch_client.indices.refreshed_index == "warehouse_field_values"


def test_elasticsearch_field_value_writer_skips_create_when_index_exists():
    elasticsearch_client = FakeElasticsearchClient(index_exists=True)
    writer = ElasticsearchWarehouseFieldValueWriter(elasticsearch_client)

    writer.ensure_index()

    assert elasticsearch_client.indices.created is False
