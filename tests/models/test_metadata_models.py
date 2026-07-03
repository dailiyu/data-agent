from app.models.metadata import ColumnInfo, ColumnMetric, MetricInfo, TableInfo


def test_table_info_mapping():
    assert TableInfo.__tablename__ == "table_info"
    assert TableInfo.__table__.columns["id"].primary_key is True
    assert "name" in TableInfo.__table__.columns
    assert "role" in TableInfo.__table__.columns
    assert "description" in TableInfo.__table__.columns


def test_column_info_mapping():
    assert ColumnInfo.__tablename__ == "column_info"
    assert ColumnInfo.__table__.columns["id"].primary_key is True
    assert "name" in ColumnInfo.__table__.columns
    assert "type" in ColumnInfo.__table__.columns
    assert "role" in ColumnInfo.__table__.columns
    assert "examples" in ColumnInfo.__table__.columns
    assert "description" in ColumnInfo.__table__.columns
    assert "alias" in ColumnInfo.__table__.columns
    assert "table_id" in ColumnInfo.__table__.columns


def test_metric_info_mapping():
    assert MetricInfo.__tablename__ == "metric_info"
    assert MetricInfo.__table__.columns["id"].primary_key is True
    assert "name" in MetricInfo.__table__.columns
    assert "description" in MetricInfo.__table__.columns
    assert "relevant_columns" in MetricInfo.__table__.columns
    assert "alias" in MetricInfo.__table__.columns


def test_column_metric_mapping():
    assert ColumnMetric.__tablename__ == "column_metric"
    assert ColumnMetric.__table__.columns["column_id"].primary_key is True
    assert ColumnMetric.__table__.columns["metric_id"].primary_key is True
