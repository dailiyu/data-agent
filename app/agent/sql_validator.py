import re
from dataclasses import dataclass


FORBIDDEN_SQL_KEYWORDS = {
    "insert",
    "update",
    "delete",
    "drop",
    "alter",
    "truncate",
    "create",
    "replace",
    "grant",
    "revoke",
}


@dataclass(frozen=True)
class SqlValidationResult:
    valid: bool
    error: str | None = None


def validate_sql_statement(sql: str) -> SqlValidationResult:
    normalized_sql = _normalize_sql(sql)
    if not normalized_sql:
        return SqlValidationResult(valid=False, error="SQL is empty")

    if ";" in normalized_sql:
        return SqlValidationResult(
            valid=False,
            error="Only a single SELECT statement is allowed",
        )

    first_token = normalized_sql.split(maxsplit=1)[0].lower()
    if first_token != "select":
        return SqlValidationResult(
            valid=False,
            error="Only SELECT statements are allowed",
        )

    lowered_sql = normalized_sql.lower()
    for keyword in FORBIDDEN_SQL_KEYWORDS:
        if re.search(rf"\b{keyword}\b", lowered_sql):
            return SqlValidationResult(
                valid=False,
                error=f"Forbidden SQL keyword: {keyword}",
            )

    return SqlValidationResult(valid=True)


def _normalize_sql(sql: str) -> str:
    return sql.strip().rstrip(";").strip()
