from sqlalchemy import text

from app.client.mysql_client import get_mysql_session_factory


DEFAULT_SQL_RESULT_LIMIT = 100


def execute_sql_query(sql: str, limit: int = DEFAULT_SQL_RESULT_LIMIT) -> list[dict]:
    session_factory = get_mysql_session_factory("warehouse")
    with session_factory() as session:
        rows = session.execute(text(sql)).mappings().fetchmany(limit)
        return [dict(row) for row in rows]
