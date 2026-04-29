from asyncio import Lock as AsyncLock
from threading import Lock

from qdrant_client import AsyncQdrantClient, QdrantClient

from app.config import load_app_config


def _get_qdrant_http_url() -> str:
    qdrant_config = load_app_config().get("qdrant", {})
    url = qdrant_config.get("http_url")
    if not url:
        raise ValueError("Missing qdrant.http_url in app config")

    return url


class QdrantClientSingleton:
    _instance: QdrantClient | None = None
    _lock = Lock()

    @classmethod
    def get_client(cls) -> QdrantClient:
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = QdrantClient(url=_get_qdrant_http_url())

        return cls._instance

    @classmethod
    def reset(cls) -> None:
        with cls._lock:
            cls._instance = None


class AsyncQdrantClientSingleton:
    _instance: AsyncQdrantClient | None = None
    _lock = AsyncLock()

    @classmethod
    async def get_client(cls) -> AsyncQdrantClient:
        if cls._instance is None:
            async with cls._lock:
                if cls._instance is None:
                    cls._instance = AsyncQdrantClient(url=_get_qdrant_http_url())

        return cls._instance

    @classmethod
    async def reset_async(cls) -> None:
        async with cls._lock:
            cls._instance = None


def get_qdrant_client() -> QdrantClient:
    return QdrantClientSingleton.get_client()


async def get_async_qdrant_client() -> AsyncQdrantClient:
    return await AsyncQdrantClientSingleton.get_client()
