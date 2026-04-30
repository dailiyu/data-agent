import asyncio

import pytest

from app.client.elasticsearch_client import (
    AsyncElasticsearchClientSingleton,
    ElasticsearchClientSingleton,
    get_async_elasticsearch_client,
    get_elasticsearch_client,
)
from app.config import load_app_config


def test_elasticsearch_client_is_singleton():
    ElasticsearchClientSingleton.reset()

    first_client = get_elasticsearch_client()
    second_client = get_elasticsearch_client()

    assert first_client is second_client


def test_elasticsearch_client_reset_rebuilds_instance():
    ElasticsearchClientSingleton.reset()

    first_client = get_elasticsearch_client()
    ElasticsearchClientSingleton.reset()
    second_client = get_elasticsearch_client()

    assert first_client is not second_client


def test_async_elasticsearch_client_is_singleton():
    async def run_test():
        await AsyncElasticsearchClientSingleton.reset_async()

        first_client = await get_async_elasticsearch_client()
        second_client = await get_async_elasticsearch_client()

        assert first_client is second_client

    asyncio.run(run_test())


def test_async_elasticsearch_client_reset_rebuilds_instance():
    async def run_test():
        await AsyncElasticsearchClientSingleton.reset_async()

        first_client = await get_async_elasticsearch_client()
        await AsyncElasticsearchClientSingleton.reset_async()
        second_client = await get_async_elasticsearch_client()

        assert first_client is not second_client

    asyncio.run(run_test())


def test_elasticsearch_client_requires_url(monkeypatch):
    ElasticsearchClientSingleton.reset()
    monkeypatch.setattr(
        "app.client.elasticsearch_client.load_app_config",
        lambda: {"elasticsearch": {}},
    )

    with pytest.raises(ValueError, match="Missing elasticsearch.url"):
        get_elasticsearch_client()


def test_async_elasticsearch_client_requires_url(monkeypatch):
    async def run_test():
        await AsyncElasticsearchClientSingleton.reset_async()
        monkeypatch.setattr(
            "app.client.elasticsearch_client.load_app_config",
            lambda: {"elasticsearch": {}},
        )

        with pytest.raises(ValueError, match="Missing elasticsearch.url"):
            await get_async_elasticsearch_client()

    asyncio.run(run_test())


def teardown_function():
    ElasticsearchClientSingleton.reset()
    load_app_config.cache_clear()
