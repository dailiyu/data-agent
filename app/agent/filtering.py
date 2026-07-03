from app.agent.retrieval import RetrievalItem


METRIC_FALLBACK_TOP_K = 3
TABLE_CONTEXT_TOP_K = 8


def filter_metric_items(
    question: str,
    keywords: list[str],
    metrics: list[RetrievalItem],
) -> list[RetrievalItem]:
    direct_matches = [
        metric for metric in metrics if _metric_directly_matches(question, keywords, metric)
    ]
    if direct_matches:
        return sorted(direct_matches, key=_metric_filter_score, reverse=True)

    return sorted(metrics, key=_metric_filter_score, reverse=True)[:METRIC_FALLBACK_TOP_K]


def filter_table_items(
    keywords: list[str],
    metrics: list[RetrievalItem],
    columns: list[RetrievalItem],
    field_values: list[RetrievalItem],
) -> list[RetrievalItem]:
    must_keep_ids = _build_must_keep_column_ids(metrics, field_values)
    sorted_columns = sorted(
        columns,
        key=lambda column: _column_filter_score(column, must_keep_ids, keywords),
        reverse=True,
    )

    selected: list[RetrievalItem] = []
    seen: set[str] = set()
    for column in sorted_columns:
        if column.id in must_keep_ids and column.id not in seen:
            selected.append(column)
            seen.add(column.id)

    for column in sorted_columns:
        if len(selected) >= TABLE_CONTEXT_TOP_K:
            break
        if column.id not in seen:
            selected.append(column)
            seen.add(column.id)

    return selected


def _metric_directly_matches(
    question: str,
    keywords: list[str],
    metric: RetrievalItem,
) -> bool:
    payload = metric.payload
    metric_name = payload.get("metric_name") or ""
    aliases = payload.get("alias") or []
    direct_terms = [metric_name, *aliases]
    return any(
        term and (term in question or term in keywords)
        for term in direct_terms
    )


def _metric_filter_score(metric: RetrievalItem) -> float:
    return metric.score


def _build_must_keep_column_ids(
    metrics: list[RetrievalItem],
    field_values: list[RetrievalItem],
) -> set[str]:
    must_keep_ids: set[str] = set()
    for metric in metrics:
        for column_id in metric.payload.get("relevant_columns") or []:
            must_keep_ids.add(f"column:{column_id}")

    for field_value in field_values:
        column_id = field_value.payload.get("column_id")
        if column_id:
            must_keep_ids.add(f"column:{column_id}")

    return must_keep_ids


def _column_filter_score(
    column: RetrievalItem,
    must_keep_ids: set[str],
    keywords: list[str],
) -> float:
    score = column.score
    if column.id in must_keep_ids:
        score += 100

    searchable_text = " ".join(
        str(value)
        for key, value in column.payload.items()
        if key in {"column_id", "column_name", "description", "text"}
    )
    score += sum(1 for keyword in keywords if keyword and keyword in searchable_text)
    return score
