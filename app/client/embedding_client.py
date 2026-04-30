from asyncio import Lock as AsyncLock
from dataclasses import dataclass
from threading import Lock
from typing import Any

import httpx

from app.config import load_app_config


@dataclass(frozen=True)
class EmbeddingSettings:
    url: str
    model: str


def _get_embedding_settings() -> EmbeddingSettings:
    embedding_config = load_app_config().get("embedding", {})
    url = embedding_config.get("url")
    if not url:
        raise ValueError("Missing embedding.url in app config")

    model = embedding_config.get("model")
    if not model:
        raise ValueError("Missing embedding.model in app config")

    return EmbeddingSettings(url=url, model=model)


def _parse_embedding_response(payload: Any) -> list[list[float]]:
    if isinstance(payload, dict):
        if "data" in payload:
            return [item["embedding"] for item in payload["data"]]
        if "embeddings" in payload:
            return payload["embeddings"]

    if isinstance(payload, list):
        if not payload:
            return []
        if all(isinstance(value, int | float) for value in payload):
            return [payload]
        return payload

    raise ValueError("Unexpected embedding response format")


class EmbeddingClient:
    def __init__(
        self,
        settings: EmbeddingSettings,
        client: httpx.Client | None = None,
    ) -> None:
        self.settings = settings
        self._client = client or httpx.Client(base_url=settings.url, timeout=30.0)

    def embed(self, text: str) -> list[float]:
        return self.embed_batch([text])[0]

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        response = self._client.post("/embed", json={"inputs": texts})
        response.raise_for_status()
        return _parse_embedding_response(response.json())

    def close(self) -> None:
        self._client.close()


class AsyncEmbeddingClient:
    def __init__(
        self,
        settings: EmbeddingSettings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self._client = client or httpx.AsyncClient(base_url=settings.url, timeout=30.0)

    async def embed(self, text: str) -> list[float]:
        return (await self.embed_batch([text]))[0]

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        response = await self._client.post("/embed", json={"inputs": texts})
        response.raise_for_status()
        return _parse_embedding_response(response.json())

    async def close(self) -> None:
        await self._client.aclose()


class EmbeddingClientSingleton:
    _instance: EmbeddingClient | None = None
    _lock = Lock()

    @classmethod
    def get_client(cls) -> EmbeddingClient:
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = EmbeddingClient(_get_embedding_settings())

        return cls._instance

    @classmethod
    def reset(cls) -> None:
        with cls._lock:
            if cls._instance is not None:
                cls._instance.close()
                cls._instance = None


class AsyncEmbeddingClientSingleton:
    _instance: AsyncEmbeddingClient | None = None
    _lock = AsyncLock()

    @classmethod
    async def get_client(cls) -> AsyncEmbeddingClient:
        if cls._instance is None:
            async with cls._lock:
                if cls._instance is None:
                    cls._instance = AsyncEmbeddingClient(_get_embedding_settings())

        return cls._instance

    @classmethod
    async def reset_async(cls) -> None:
        async with cls._lock:
            if cls._instance is not None:
                await cls._instance.close()
                cls._instance = None


def get_embedding_client() -> EmbeddingClient:
    return EmbeddingClientSingleton.get_client()


async def get_async_embedding_client() -> AsyncEmbeddingClient:
    return await AsyncEmbeddingClientSingleton.get_client()
