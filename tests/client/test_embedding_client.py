import asyncio
import json

import httpx
import pytest

from app.client.embedding_client import (
    AsyncEmbeddingClient,
    AsyncEmbeddingClientSingleton,
    EmbeddingClient,
    EmbeddingClientSingleton,
    EmbeddingSettings,
    get_async_embedding_client,
    get_embedding_client,
)
from app.config import load_app_config


def test_embedding_client_is_singleton():
    EmbeddingClientSingleton.reset()

    first_client = get_embedding_client()
    second_client = get_embedding_client()

    assert first_client is second_client


def test_embedding_client_reset_rebuilds_instance():
    EmbeddingClientSingleton.reset()

    first_client = get_embedding_client()
    EmbeddingClientSingleton.reset()
    second_client = get_embedding_client()

    assert first_client is not second_client


def test_async_embedding_client_is_singleton():
    async def run_test():
        await AsyncEmbeddingClientSingleton.reset_async()

        first_client = await get_async_embedding_client()
        second_client = await get_async_embedding_client()

        assert first_client is second_client

    asyncio.run(run_test())


def test_async_embedding_client_reset_rebuilds_instance():
    async def run_test():
        await AsyncEmbeddingClientSingleton.reset_async()

        first_client = await get_async_embedding_client()
        await AsyncEmbeddingClientSingleton.reset_async()
        second_client = await get_async_embedding_client()

        assert first_client is not second_client

    asyncio.run(run_test())


def test_embedding_client_posts_texts_to_embed_endpoint():
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=[[0.1, 0.2], [0.3, 0.4]])

    transport = httpx.MockTransport(handler)
    client = EmbeddingClient(
        EmbeddingSettings(url="http://embedding", model="test-model"),
        client=httpx.Client(base_url="http://embedding", transport=transport),
    )

    embeddings = client.embed_batch(["hello", "world"])

    assert embeddings == [[0.1, 0.2], [0.3, 0.4]]
    assert requests[0].url == "http://embedding/embed"
    assert json.loads(requests[0].content) == {"inputs": ["hello", "world"]}


def test_embedding_client_embed_returns_first_embedding():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[[0.1, 0.2]])

    transport = httpx.MockTransport(handler)
    client = EmbeddingClient(
        EmbeddingSettings(url="http://embedding", model="test-model"),
        client=httpx.Client(base_url="http://embedding", transport=transport),
    )

    assert client.embed("hello") == [0.1, 0.2]


def test_async_embedding_client_posts_texts_to_embed_endpoint():
    async def run_test():
        requests: list[httpx.Request] = []

        async def handler(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            return httpx.Response(200, json=[[0.1, 0.2]])

        transport = httpx.MockTransport(handler)
        client = AsyncEmbeddingClient(
            EmbeddingSettings(url="http://embedding", model="test-model"),
            client=httpx.AsyncClient(base_url="http://embedding", transport=transport),
        )

        embeddings = await client.embed_batch(["hello"])

        assert embeddings == [[0.1, 0.2]]
        assert requests[0].url == "http://embedding/embed"
        assert json.loads(requests[0].content) == {"inputs": ["hello"]}

    asyncio.run(run_test())


def test_embedding_client_requires_url(monkeypatch):
    EmbeddingClientSingleton.reset()
    monkeypatch.setattr(
        "app.client.embedding_client.load_app_config",
        lambda: {"embedding": {"model": "bge-large-zh-v1.5"}},
    )

    with pytest.raises(ValueError, match="Missing embedding.url"):
        get_embedding_client()


def test_embedding_client_requires_model(monkeypatch):
    EmbeddingClientSingleton.reset()
    monkeypatch.setattr(
        "app.client.embedding_client.load_app_config",
        lambda: {"embedding": {"url": "http://localhost:8081"}},
    )

    with pytest.raises(ValueError, match="Missing embedding.model"):
        get_embedding_client()


def test_async_embedding_client_requires_url(monkeypatch):
    async def run_test():
        await AsyncEmbeddingClientSingleton.reset_async()
        monkeypatch.setattr(
            "app.client.embedding_client.load_app_config",
            lambda: {"embedding": {"model": "bge-large-zh-v1.5"}},
        )

        with pytest.raises(ValueError, match="Missing embedding.url"):
            await get_async_embedding_client()

    asyncio.run(run_test())


def teardown_function():
    EmbeddingClientSingleton.reset()
    load_app_config.cache_clear()
