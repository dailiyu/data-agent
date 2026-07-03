from app.agent.sql_executor import execute_sql_query


class FakeMappingResult:
    def fetchmany(self, limit: int):
        assert limit == 100
        return [{"sales_amount": 100}, {"sales_amount": 200}]


class FakeExecuteResult:
    def mappings(self):
        return FakeMappingResult()


class FakeSession:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return None

    def execute(self, sql):
        self.sql = sql
        return FakeExecuteResult()


def test_execute_sql_query_returns_dict_rows(monkeypatch):
    fake_session = FakeSession()
    monkeypatch.setattr(
        "app.agent.sql_executor.get_mysql_session_factory",
        lambda database_key: lambda: fake_session,
    )

    rows = execute_sql_query("SELECT 1")

    assert rows == [{"sales_amount": 100}, {"sales_amount": 200}]
