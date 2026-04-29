from asyncio import Lock as AsyncLock
from threading import Lock

from elasticsearch import AsyncElasticsearch, Elasticsearch

from app.config import load_app_config


def _get_elasticsearch_url() -> str:
    elasticsearch_config = load_app_config().get("elasticsearch", {})
    url = elasticsearch_config.get("url")
    if not url:
        raise ValueError("Missing elasticsearch.url in app config")

    return url


class ElasticsearchClientSingleton:
    _instance: Elasticsearch | None = None
    _lock = Lock()

    @classmethod
    def get_client(cls) -> Elasticsearch:
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = Elasticsearch(_get_elasticsearch_url())

        return cls._instance

    @classmethod
    def reset(cls) -> None:
        with cls._lock:
            cls._instance = None


class AsyncElasticsearchClientSingleton:
    _instance: AsyncElasticsearch | None = None
    _lock = AsyncLock()

    @classmethod
    async def get_client(cls) -> AsyncElasticsearch:
        if cls._instance is None:
            async with cls._lock:
                if cls._instance is None:
                    cls._instance = AsyncElasticsearch(_get_elasticsearch_url())

        return cls._instance

    @classmethod
    async def reset_async(cls) -> None:
        async with cls._lock:
            cls._instance = None


def get_elasticsearch_client() -> Elasticsearch:
    return ElasticsearchClientSingleton.get_client()


async def get_async_elasticsearch_client() -> AsyncElasticsearch:
    return await AsyncElasticsearchClientSingleton.get_client()
