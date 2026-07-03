from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.agent.retrieval import RetrievalItem

if TYPE_CHECKING:
    from app.agent.state import QueryAgentState


def build_extra_context(state: QueryAgentState) -> list[dict[str, Any]]:
    contexts: list[dict[str, Any]] = [_build_sql_policy_context()]
    metrics = state.get("filtered_metric_results", [])
    field_values = _get_field_values(state)
    table_items = state.get("filtered_table_results", [])

    contexts.extend(_build_metric_context(metric) for metric in metrics)
    contexts.extend(_build_where_context(field_value) for field_value in field_values)
    contexts.extend(_build_join_hints(table_items))
    return contexts


def infer_metric_expression(
    description: str,
    relevant_columns: list[str],
) -> str:
    if not relevant_columns:
        return ""

    if "除以" in description:
        return "DERIVED_METRIC"

    column = relevant_columns[0]
    if "求和" in description:
        return f"SUM({column})"
    if "计数" in description:
        return f"COUNT({column})"

    return column


def _build_sql_policy_context() -> dict[str, Any]:
    return {
        "type": "sql_policy",
        "dialect": "mysql",
        "allowed_statement": "select_only",
        "default_limit": 100,
    }


def _build_metric_context(metric: RetrievalItem) -> dict[str, Any]:
    payload = metric.payload
    description = payload.get("description") or ""
    relevant_columns = payload.get("relevant_columns") or []
    return {
        "type": "metric_context",
        "metric_id": payload.get("metric_id"),
        "metric_name": payload.get("metric_name"),
        "description": description,
        "relevant_columns": relevant_columns,
        "suggested_expression": infer_metric_expression(
            description=description,
            relevant_columns=relevant_columns,
        ),
    }


def _build_where_context(field_value: RetrievalItem) -> dict[str, Any]:
    return {
        "type": "where_candidate",
        "column_id": field_value.payload.get("column_id"),
        "operator": "=",
        "value": field_value.payload.get("value"),
    }


def _build_join_hints(table_items: list[RetrievalItem]) -> list[dict[str, Any]]:
    columns_by_table: dict[str, set[str]] = {}
    for item in table_items:
        column_id = item.payload.get("column_id")
        if not column_id or "." not in column_id:
            continue
        table_id, column_name = column_id.split(".", 1)
        columns_by_table.setdefault(table_id, set()).add(column_name)

    hints: list[dict[str, Any]] = []
    fact_tables = [table_id for table_id in columns_by_table if table_id.startswith("fact_")]
    dim_tables = [table_id for table_id in columns_by_table if table_id.startswith("dim_")]
    for fact_table in fact_tables:
        fact_columns = columns_by_table[fact_table]
        for dim_table in dim_tables:
            dim_key = f"{dim_table.removeprefix('dim_')}_id"
            if dim_key in fact_columns and dim_key in columns_by_table[dim_table]:
                hints.append(
                    {
                        "type": "join_hint",
                        "left_table": fact_table,
                        "left_column": dim_key,
                        "right_table": dim_table,
                        "right_column": dim_key,
                    }
                )
                continue

            hints.append(
                {
                    "type": "join_hint",
                    "left_table": fact_table,
                    "left_column": dim_key,
                    "right_table": dim_table,
                    "right_column": dim_key,
                }
            )

    return hints


def _get_field_values(state: QueryAgentState) -> list[RetrievalItem]:
    merged_results = state.get("merged_retrieval_results")
    if merged_results is None:
        return []

    return merged_results.field_values
