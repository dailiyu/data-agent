from app.schemas.metadata import WarehouseMetricSearchDocument
from app.services.warehouse_metric_fulltext_index_service import (
    ElasticsearchWarehouseMetricWriter,
    WarehouseMetricFullTextIndexService,
)


class FakeMetricReader:
    def list_documents(self) -> list[WarehouseMetricSearchDocument]:
        return [
            WarehouseMetricSearchDocument(
                id="sales_amount",
                text="指标名: 销售额",
                body={"metric_id": "sales_amount", "metric_name": "销售额"},
            )
        ]


class FakeMetricWriter:
    def __init__(self) -> None:
        self.index_ensured = False
        self.documents: list[WarehouseMetricSearchDocument] = []

    def ensure_index(self) -> None:
        self.index_ensured = True

    def upsert_documents(self, documents: list[WarehouseMetricSearchDocument]) -> None:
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


def test_metric_fulltext_index_service_syncs_documents():
    writer = FakeMetricWriter()
    service = WarehouseMetricFullTextIndexService(
        reader=FakeMetricReader(),
        writer=writer,
    )

    result = service.sync()

    assert result.metric_count == 1
    assert writer.index_ensured is True
    assert writer.documents[0].id == "sales_amount"


def test_elasticsearch_metric_writer_creates_index_and_upserts_documents():
    elasticsearch_client = FakeElasticsearchClient(index_exists=False)
    writer = ElasticsearchWarehouseMetricWriter(
        elasticsearch_client=elasticsearch_client,
        index_name="warehouse_metrics",
    )
    document = WarehouseMetricSearchDocument(
        id="sales_amount",
        text="指标名: 销售额",
        body={"metric_id": "sales_amount", "metric_name": "销售额"},
    )

    writer.ensure_index()
    writer.upsert_documents([document])

    assert elasticsearch_client.indices.created is True
    assert elasticsearch_client.indices.create_kwargs["index"] == "warehouse_metrics"
    assert (
        elasticsearch_client.indices.create_kwargs["mappings"]["properties"]["text"][
            "analyzer"
        ]
        == "ik_max_word"
    )
    assert elasticsearch_client.index_calls == [
        {
            "index": "warehouse_metrics",
            "id": "sales_amount",
            "document": document.body,
        }
    ]
    assert elasticsearch_client.indices.refreshed_index == "warehouse_metrics"


def test_elasticsearch_metric_writer_skips_create_when_index_exists():
    elasticsearch_client = FakeElasticsearchClient(index_exists=True)
    writer = ElasticsearchWarehouseMetricWriter(elasticsearch_client)

    writer.ensure_index()

    assert elasticsearch_client.indices.created is False
