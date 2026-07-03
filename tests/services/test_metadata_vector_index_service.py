from app.schemas.metadata import MetadataVectorDocument
from app.services.metadata_vector_index_service import (
    MetadataVectorIndexService,
    build_stable_point_id,
    _embed_texts_in_batches,
)


class FakeDocumentReader:
    def list_documents(self) -> list[MetadataVectorDocument]:
        return [
            MetadataVectorDocument(
                id="table:fact_order",
                doc_type="table",
                text="表名: fact_order",
                payload={"doc_type": "table", "table_id": "fact_order"},
            ),
            MetadataVectorDocument(
                id="column:fact_order.order_amount",
                doc_type="column",
                text="字段名: order_amount",
                payload={
                    "doc_type": "column",
                    "table_id": "fact_order",
                    "column_id": "fact_order.order_amount",
                },
            ),
            MetadataVectorDocument(
                id="metric:sales_amount",
                doc_type="metric",
                text="指标名: 销售额",
                payload={"doc_type": "metric", "metric_id": "sales_amount"},
            ),
        ]


class FakeEmbeddingClient:
    def __init__(self) -> None:
        self.texts: list[str] = []

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        self.texts = texts
        return [[0.1, 0.2], [0.3, 0.4], [0.5, 0.6]]


class FakeBatchingEmbeddingClient:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(texts)
        return [[float(index), 0.0] for index, _ in enumerate(texts)]


class FakeVectorWriter:
    def __init__(self) -> None:
        self.collection_ensured = False
        self.documents: list[MetadataVectorDocument] = []
        self.vectors: list[list[float]] = []

    def ensure_collection(self) -> None:
        self.collection_ensured = True

    def upsert_documents(
        self,
        documents: list[MetadataVectorDocument],
        vectors: list[list[float]],
    ) -> None:
        self.documents = documents
        self.vectors = vectors


def test_build_stable_point_id():
    first_id = build_stable_point_id("table:fact_order")
    second_id = build_stable_point_id("table:fact_order")
    other_id = build_stable_point_id("column:fact_order.order_amount")

    assert first_id == second_id
    assert first_id != other_id


def test_metadata_vector_index_service_syncs_documents():
    embedding_client = FakeEmbeddingClient()
    vector_writer = FakeVectorWriter()
    service = MetadataVectorIndexService(
        reader=FakeDocumentReader(),
        embedding_client=embedding_client,
        vector_writer=vector_writer,
    )

    result = service.sync()

    assert result.table_count == 1
    assert result.column_count == 1
    assert result.metric_count == 1
    assert result.total_count == 3
    assert embedding_client.texts == [
        "表名: fact_order",
        "字段名: order_amount",
        "指标名: 销售额",
    ]
    assert vector_writer.collection_ensured is True
    assert [document.id for document in vector_writer.documents] == [
        "table:fact_order",
        "column:fact_order.order_amount",
        "metric:sales_amount",
    ]
    assert vector_writer.vectors == [[0.1, 0.2], [0.3, 0.4], [0.5, 0.6]]


def test_embed_texts_in_batches():
    embedding_client = FakeBatchingEmbeddingClient()

    vectors = _embed_texts_in_batches(
        embedding_client=embedding_client,
        texts=["a", "b", "c"],
        batch_size=2,
    )

    assert vectors == [[0.0, 0.0], [1.0, 0.0], [0.0, 0.0]]
    assert embedding_client.calls == [["a", "b"], ["c"]]
