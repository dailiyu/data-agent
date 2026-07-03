import asyncio

import pytest

from app.client.mysql_client import (
    AsyncMysqlClientSingleton,
    Base,
    MysqlClientSingleton,
    get_async_mysql_engine,
    get_async_mysql_session_factory,
    get_mysql_engine,
    get_mysql_session_factory,
)
from app.config import load_app_config


def test_mysql_base_is_declarative_base():
    assert hasattr(Base, "metadata")


def test_mysql_engine_is_singleton_for_same_database_key():
    MysqlClientSingleton.reset()

    first_engine = get_mysql_engine()
    second_engine = get_mysql_engine("metadata")

    assert first_engine is second_engine


def test_mysql_engine_reset_rebuilds_instance():
    MysqlClientSingleton.reset()

    first_engine = get_mysql_engine()
    MysqlClientSingleton.reset()
    second_engine = get_mysql_engine()

    assert first_engine is not second_engine


def test_mysql_engine_supports_metadata_and_warehouse_databases():
    MysqlClientSingleton.reset()

    metadata_engine = get_mysql_engine("metadata")
    warehouse_engine = get_mysql_engine("warehouse")

    assert metadata_engine is not warehouse_engine
    assert metadata_engine.url.database == "meta"
    assert warehouse_engine.url.database == "dw"
    assert metadata_engine.url.drivername == "mysql+pymysql"
    assert warehouse_engine.url.drivername == "mysql+pymysql"


def test_mysql_session_factory_binds_to_engine():
    MysqlClientSingleton.reset()

    engine = get_mysql_engine("warehouse")
    session_factory = get_mysql_session_factory("warehouse")

    assert session_factory.kw["bind"] is engine
    assert session_factory.kw["expire_on_commit"] is False


def test_mysql_session_factory_can_be_created_before_engine_lookup():
    MysqlClientSingleton.reset()

    session_factory = get_mysql_session_factory("metadata")

    assert session_factory.kw["bind"] is get_mysql_engine("metadata")


def test_async_mysql_engine_is_singleton_for_same_database_key():
    async def run_test():
        await AsyncMysqlClientSingleton.reset_async()

        first_engine = await get_async_mysql_engine()
        second_engine = await get_async_mysql_engine("metadata")

        assert first_engine is second_engine

    asyncio.run(run_test())


def test_async_mysql_engine_reset_rebuilds_instance():
    async def run_test():
        await AsyncMysqlClientSingleton.reset_async()

        first_engine = await get_async_mysql_engine()
        await AsyncMysqlClientSingleton.reset_async()
        second_engine = await get_async_mysql_engine()

        assert first_engine is not second_engine

    asyncio.run(run_test())


def test_async_mysql_engine_supports_metadata_and_warehouse_databases():
    async def run_test():
        await AsyncMysqlClientSingleton.reset_async()

        metadata_engine = await get_async_mysql_engine("metadata")
        warehouse_engine = await get_async_mysql_engine("warehouse")

        assert metadata_engine is not warehouse_engine
        assert metadata_engine.url.database == "meta"
        assert warehouse_engine.url.database == "dw"
        assert metadata_engine.url.drivername == "mysql+aiomysql"
        assert warehouse_engine.url.drivername == "mysql+aiomysql"

    asyncio.run(run_test())


def test_async_mysql_session_factory_binds_to_engine():
    async def run_test():
        await AsyncMysqlClientSingleton.reset_async()

        engine = await get_async_mysql_engine("warehouse")
        session_factory = await get_async_mysql_session_factory("warehouse")

        assert session_factory.kw["bind"] is engine
        assert session_factory.kw["expire_on_commit"] is False

    asyncio.run(run_test())


def test_async_mysql_session_factory_can_be_created_before_engine_lookup():
    async def run_test():
        await AsyncMysqlClientSingleton.reset_async()

        session_factory = await get_async_mysql_session_factory("metadata")

        assert session_factory.kw["bind"] is await get_async_mysql_engine("metadata")

    asyncio.run(run_test())


def test_mysql_engine_requires_host(monkeypatch):
    MysqlClientSingleton.reset()
    monkeypatch.setattr(
        "app.client.mysql_client.load_app_config",
        lambda: {"mysql": {"port": 3306, "user": "u", "password": "p", "databases": {}}},
    )

    with pytest.raises(ValueError, match="Missing mysql.host"):
        get_mysql_engine()


def test_mysql_engine_requires_databases_mapping(monkeypatch):
    MysqlClientSingleton.reset()
    monkeypatch.setattr(
        "app.client.mysql_client.load_app_config",
        lambda: {
            "mysql": {
                "host": "localhost",
                "port": 3306,
                "user": "u",
                "password": "p",
                "databases": [],
            }
        },
    )

    with pytest.raises(ValueError, match="mysql.databases must be a mapping"):
        get_mysql_engine()


def test_mysql_engine_requires_metadata_database(monkeypatch):
    MysqlClientSingleton.reset()
    monkeypatch.setattr(
        "app.client.mysql_client.load_app_config",
        lambda: {
            "mysql": {
                "host": "localhost",
                "port": 3306,
                "user": "u",
                "password": "p",
                "databases": {"warehouse": "dw"},
            }
        },
    )

    with pytest.raises(ValueError, match="Missing mysql.databases.metadata"):
        get_mysql_engine()


def test_mysql_engine_rejects_unknown_database_key():
    MysqlClientSingleton.reset()

    with pytest.raises(ValueError, match="Unknown mysql database key: unknown"):
        get_mysql_engine("unknown")


def test_async_mysql_engine_rejects_unknown_database_key():
    async def run_test():
        await AsyncMysqlClientSingleton.reset_async()

        with pytest.raises(ValueError, match="Unknown mysql database key: unknown"):
            await get_async_mysql_engine("unknown")

    asyncio.run(run_test())


def teardown_function():
    MysqlClientSingleton.reset()
    load_app_config.cache_clear()
