import asyncio

import pytest

from app.client.qdrant_client import (
    AsyncQdrantClientSingleton,
    QdrantClientSingleton,
    get_async_qdrant_client,
    get_qdrant_client,
)
from app.config import load_app_config


def test_qdrant_client_is_singleton():
    QdrantClientSingleton.reset()

    first_client = get_qdrant_client()
    second_client = get_qdrant_client()

    assert first_client is second_client


def test_qdrant_client_reset_rebuilds_instance():
    QdrantClientSingleton.reset()

    first_client = get_qdrant_client()
    QdrantClientSingleton.reset()
    second_client = get_qdrant_client()

    assert first_client is not second_client


def test_async_qdrant_client_is_singleton():
    async def run_test():
        await AsyncQdrantClientSingleton.reset_async()

        first_client = await get_async_qdrant_client()
        second_client = await get_async_qdrant_client()

        assert first_client is second_client

    asyncio.run(run_test())


def test_async_qdrant_client_reset_rebuilds_instance():
    async def run_test():
        await AsyncQdrantClientSingleton.reset_async()

        first_client = await get_async_qdrant_client()
        await AsyncQdrantClientSingleton.reset_async()
        second_client = await get_async_qdrant_client()

        assert first_client is not second_client

    asyncio.run(run_test())


def test_qdrant_client_requires_http_url(monkeypatch):
    QdrantClientSingleton.reset()
    monkeypatch.setattr(
        "app.client.qdrant_client.load_app_config",
        lambda: {"qdrant": {}},
    )

    with pytest.raises(ValueError, match="Missing qdrant.http_url"):
        get_qdrant_client()


def test_async_qdrant_client_requires_http_url(monkeypatch):
    async def run_test():
        await AsyncQdrantClientSingleton.reset_async()
        monkeypatch.setattr(
            "app.client.qdrant_client.load_app_config",
            lambda: {"qdrant": {}},
        )

        with pytest.raises(ValueError, match="Missing qdrant.http_url"):
            await get_async_qdrant_client()

    asyncio.run(run_test())


def teardown_function():
    QdrantClientSingleton.reset()
    load_app_config.cache_clear()
