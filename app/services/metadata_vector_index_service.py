from typing import Protocol
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import models

from app.client.embedding_client import EmbeddingClient, get_embedding_client
from app.client.mysql_client import get_mysql_session_factory
from app.client.qdrant_client import get_qdrant_client
from app.repositories.metadata_knowledge_repository import MetadataKnowledgeRepository
from app.schemas.metadata import MetadataVectorDocument, MetadataVectorSyncResult


METADATA_KNOWLEDGE_COLLECTION = "metadata_knowledge"
METADATA_VECTOR_SIZE = 1024
EMBEDDING_BATCH_SIZE = 8


class MetadataDocumentReader(Protocol):
    def list_documents(self) -> list[MetadataVectorDocument]:
        pass


class MetadataVectorWriter(Protocol):
    def ensure_collection(self) -> None:
        pass

    def upsert_documents(
        self,
        documents: list[MetadataVectorDocument],
        vectors: list[list[float]],
    ) -> None:
        pass


class QdrantMetadataVectorWriter:
    def __init__(
        self,
        qdrant_client,
        collection_name: str = METADATA_KNOWLEDGE_COLLECTION,
        vector_size: int = METADATA_VECTOR_SIZE,
    ) -> None:
        self._qdrant_client = qdrant_client
        self._collection_name = collection_name
        self._vector_size = vector_size

    def ensure_collection(self) -> None:
        if self._qdrant_client.collection_exists(self._collection_name):
            return

        self._qdrant_client.create_collection(
            collection_name=self._collection_name,
            vectors_config=models.VectorParams(
                size=self._vector_size,
                distance=models.Distance.COSINE,
            ),
        )

    def upsert_documents(
        self,
        documents: list[MetadataVectorDocument],
        vectors: list[list[float]],
    ) -> None:
        points = [
            models.PointStruct(
                id=build_stable_point_id(document.id),
                vector=vector,
                payload={
                    **document.payload,
                    "id": document.id,
                    "text": document.text,
                },
            )
            for document, vector in zip(documents, vectors, strict=True)
        ]

        if points:
            self._qdrant_client.upsert(
                collection_name=self._collection_name,
                points=points,
            )


class MetadataVectorIndexService:
    def __init__(
        self,
        reader: MetadataDocumentReader,
        embedding_client: EmbeddingClient,
        vector_writer: MetadataVectorWriter,
    ) -> None:
        self._reader = reader
        self._embedding_client = embedding_client
        self._vector_writer = vector_writer

    def sync(self) -> MetadataVectorSyncResult:
        documents = self._reader.list_documents()
        table_count = sum(document.doc_type == "table" for document in documents)
        column_count = sum(document.doc_type == "column" for document in documents)
        metric_count = sum(document.doc_type == "metric" for document in documents)

        self._vector_writer.ensure_collection()
        vectors = _embed_texts_in_batches(
            embedding_client=self._embedding_client,
            texts=[document.text for document in documents],
            batch_size=EMBEDDING_BATCH_SIZE,
        )
        self._vector_writer.upsert_documents(documents, vectors)

        return MetadataVectorSyncResult(
            table_count=table_count,
            column_count=column_count,
            total_count=len(documents),
            metric_count=metric_count,
        )


def build_stable_point_id(document_id: str) -> str:
    return str(uuid5(NAMESPACE_URL, f"metadata-knowledge:{document_id}"))


def _embed_texts_in_batches(
    embedding_client: EmbeddingClient,
    texts: list[str],
    batch_size: int,
) -> list[list[float]]:
    vectors: list[list[float]] = []
    for start in range(0, len(texts), batch_size):
        vectors.extend(embedding_client.embed_batch(texts[start : start + batch_size]))

    return vectors


def sync_metadata_vector_index() -> MetadataVectorSyncResult:
    metadata_session_factory = get_mysql_session_factory("metadata")

    with metadata_session_factory() as session:
        service = MetadataVectorIndexService(
            reader=MetadataKnowledgeRepository(session),
            embedding_client=get_embedding_client(),
            vector_writer=QdrantMetadataVectorWriter(get_qdrant_client()),
        )
        return service.sync()
