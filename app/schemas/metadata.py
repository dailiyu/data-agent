from dataclasses import dataclass, field


@dataclass(frozen=True)
class TableMetadata:
    id: str
    name: str
    role: str
    description: str = ""


@dataclass(frozen=True)
class ColumnMetadata:
    id: str
    name: str
    type: str
    role: str
    table_id: str
    description: str = ""
    examples: list[str] = field(default_factory=list)
    alias: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class MetricMetadata:
    id: str
    name: str
    description: str
    relevant_columns: list[str]
    alias: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ColumnMetricRelation:
    column_id: str
    metric_id: str


@dataclass(frozen=True)
class MetadataSyncResult:
    table_count: int
    column_count: int


@dataclass(frozen=True)
class MetricSyncResult:
    metric_count: int
    relation_count: int


@dataclass(frozen=True)
class MetadataVectorDocument:
    id: str
    doc_type: str
    text: str
    payload: dict


@dataclass(frozen=True)
class MetadataVectorSyncResult:
    table_count: int
    column_count: int
    total_count: int
    metric_count: int = 0


@dataclass(frozen=True)
class WarehouseFieldSearchDocument:
    id: str
    text: str
    body: dict


@dataclass(frozen=True)
class WarehouseFieldFullTextSyncResult:
    field_count: int


@dataclass(frozen=True)
class WarehouseFieldValueSearchDocument:
    id: str
    text: str
    body: dict


@dataclass(frozen=True)
class WarehouseFieldValueFullTextSyncResult:
    field_count: int
    value_count: int


@dataclass(frozen=True)
class WarehouseMetricSearchDocument:
    id: str
    text: str
    body: dict


@dataclass(frozen=True)
class WarehouseMetricFullTextSyncResult:
    metric_count: int


@dataclass(frozen=True)
class MetadataKnowledgeBaseRebuildResult:
    table_count: int
    column_count: int
    metric_count: int
    relation_count: int
    vector_total_count: int
    field_index_count: int
    field_value_count: int
    metric_index_count: int
