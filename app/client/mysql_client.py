from asyncio import Lock as AsyncLock
from dataclasses import dataclass
from threading import Lock
from typing import Any

from sqlalchemy import URL, create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import load_app_config


DEFAULT_DATABASE_KEY = "metadata"


class Base(DeclarativeBase):
    pass


@dataclass(frozen=True)
class MysqlSettings:
    host: str
    port: int
    user: str
    password: str
    databases: dict[str, str]


def _require_config_value(config: dict[str, Any], key: str) -> Any:
    value = config.get(key)
    if value is None:
        raise ValueError(f"Missing mysql.{key} in app config")

    return value


def _get_mysql_settings() -> MysqlSettings:
    mysql_config = load_app_config().get("mysql", {})
    host = _require_config_value(mysql_config, "host")
    port = _require_config_value(mysql_config, "port")
    user = _require_config_value(mysql_config, "user")
    password = _require_config_value(mysql_config, "password")
    databases = _require_config_value(mysql_config, "databases")

    if not isinstance(databases, dict):
        raise ValueError("mysql.databases must be a mapping in app config")

    for database_key in ("metadata", "warehouse"):
        if not databases.get(database_key):
            raise ValueError(f"Missing mysql.databases.{database_key} in app config")

    return MysqlSettings(
        host=host,
        port=int(port),
        user=user,
        password=password,
        databases=databases,
    )


def _get_database_name(settings: MysqlSettings, database_key: str) -> str:
    database_name = settings.databases.get(database_key)
    if not database_name:
        raise ValueError(f"Unknown mysql database key: {database_key}")

    return database_name


def _build_mysql_url(
    settings: MysqlSettings,
    database_key: str,
    driver_name: str,
) -> URL:
    return URL.create(
        drivername=driver_name,
        username=settings.user,
        password=settings.password,
        host=settings.host,
        port=settings.port,
        database=_get_database_name(settings, database_key),
        query={"charset": "utf8mb4"},
    )


class MysqlClientSingleton:
    _engines: dict[str, Engine] = {}
    _session_factories: dict[str, sessionmaker[Session]] = {}
    _lock = Lock()

    @classmethod
    def get_engine(cls, database_key: str = DEFAULT_DATABASE_KEY) -> Engine:
        if database_key not in cls._engines:
            with cls._lock:
                if database_key not in cls._engines:
                    settings = _get_mysql_settings()
                    url = _build_mysql_url(settings, database_key, "mysql+pymysql")
                    cls._engines[database_key] = create_engine(url, pool_pre_ping=True)

        return cls._engines[database_key]

    @classmethod
    def get_session_factory(
        cls,
        database_key: str = DEFAULT_DATABASE_KEY,
    ) -> sessionmaker[Session]:
        if database_key not in cls._session_factories:
            engine = cls.get_engine(database_key)
            with cls._lock:
                if database_key not in cls._session_factories:
                    cls._session_factories[database_key] = sessionmaker(
                        bind=engine,
                        expire_on_commit=False,
                    )

        return cls._session_factories[database_key]

    @classmethod
    def reset(cls) -> None:
        with cls._lock:
            for engine in cls._engines.values():
                engine.dispose()
            cls._engines = {}
            cls._session_factories = {}


class AsyncMysqlClientSingleton:
    _engines: dict[str, AsyncEngine] = {}
    _session_factories: dict[str, async_sessionmaker[AsyncSession]] = {}
    _lock = AsyncLock()

    @classmethod
    async def get_engine(cls, database_key: str = DEFAULT_DATABASE_KEY) -> AsyncEngine:
        if database_key not in cls._engines:
            async with cls._lock:
                if database_key not in cls._engines:
                    settings = _get_mysql_settings()
                    url = _build_mysql_url(settings, database_key, "mysql+aiomysql")
                    cls._engines[database_key] = create_async_engine(
                        url,
                        pool_pre_ping=True,
                    )

        return cls._engines[database_key]

    @classmethod
    async def get_session_factory(
        cls,
        database_key: str = DEFAULT_DATABASE_KEY,
    ) -> async_sessionmaker[AsyncSession]:
        if database_key not in cls._session_factories:
            engine = await cls.get_engine(database_key)
            async with cls._lock:
                if database_key not in cls._session_factories:
                    cls._session_factories[database_key] = async_sessionmaker(
                        bind=engine,
                        expire_on_commit=False,
                    )

        return cls._session_factories[database_key]

    @classmethod
    async def reset_async(cls) -> None:
        async with cls._lock:
            for engine in cls._engines.values():
                await engine.dispose()
            cls._engines = {}
            cls._session_factories = {}


def get_mysql_engine(database_key: str = DEFAULT_DATABASE_KEY) -> Engine:
    return MysqlClientSingleton.get_engine(database_key)


def get_mysql_session_factory(
    database_key: str = DEFAULT_DATABASE_KEY,
) -> sessionmaker[Session]:
    return MysqlClientSingleton.get_session_factory(database_key)


async def get_async_mysql_engine(
    database_key: str = DEFAULT_DATABASE_KEY,
) -> AsyncEngine:
    return await AsyncMysqlClientSingleton.get_engine(database_key)


async def get_async_mysql_session_factory(
    database_key: str = DEFAULT_DATABASE_KEY,
) -> async_sessionmaker[AsyncSession]:
    return await AsyncMysqlClientSingleton.get_session_factory(database_key)
