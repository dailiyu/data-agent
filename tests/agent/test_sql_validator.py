from app.agent.sql_validator import validate_sql_statement


def test_validate_sql_statement_accepts_select():
    result = validate_sql_statement("SELECT * FROM fact_order")

    assert result.valid is True
    assert result.error is None


def test_validate_sql_statement_rejects_empty_sql():
    result = validate_sql_statement("   ")

    assert result.valid is False
    assert result.error == "SQL is empty"


def test_validate_sql_statement_rejects_non_select():
    result = validate_sql_statement("DELETE FROM fact_order")

    assert result.valid is False
    assert result.error == "Only SELECT statements are allowed"


def test_validate_sql_statement_rejects_multiple_statements():
    result = validate_sql_statement("SELECT * FROM fact_order; SELECT 1")

    assert result.valid is False
    assert result.error == "Only a single SELECT statement is allowed"


def test_validate_sql_statement_rejects_forbidden_keyword():
    result = validate_sql_statement("SELECT * FROM fact_order DROP TABLE dim_region")

    assert result.valid is False
    assert result.error == "Forbidden SQL keyword: drop"
