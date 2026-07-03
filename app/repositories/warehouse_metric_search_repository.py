from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.metadata import MetricInfo
from app.schemas.metadata import WarehouseMetricSearchDocument


class WarehouseMetricSearchRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_documents(self) -> list[WarehouseMetricSearchDocument]:
        metrics = self._session.scalars(select(MetricInfo).order_by(MetricInfo.id)).all()
        return [_build_metric_search_document(metric) for metric in metrics]


def _build_metric_search_document(metric: MetricInfo) -> WarehouseMetricSearchDocument:
    description = metric.description or ""
    aliases = metric.alias or []
    relevant_columns = metric.relevant_columns or []
    text = (
        f"指标名: {metric.name or ''}\n"
        f"指标ID: {metric.id}\n"
        f"指标描述: {description}\n"
        f"指标别名: {', '.join(aliases)}\n"
        f"关联字段: {', '.join(relevant_columns)}"
    )

    return WarehouseMetricSearchDocument(
        id=metric.id,
        text=text,
        body={
            "metric_id": metric.id,
            "metric_name": metric.name,
            "description": description,
            "alias": aliases,
            "relevant_columns": relevant_columns,
            "text": text,
        },
    )
