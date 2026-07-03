import pytest
from langchain_core.messages import AIMessage

from app.agent.retrieval import MergedRetrievalResult, RetrievalItem
from app.agent.sql_generator import (
    SqlGenerator,
    build_sql_generation_prompt,
    parse_sql_generation_response,
)


class FakeChatModel:
    def __init__(self, content: str) -> None:
        self.content = content
        self.messages = None

    def invoke(self, input):
        self.messages = input
        return AIMessage(content=self.content)


def test_build_sql_generation_prompt_contains_context():
    state = {
        "question": "查询华东地区销售额",
        "filtered_metric_results": [
            RetrievalItem(
                id="metric:sales_amount",
                item_type="metric",
                source="metric_info",
                retriever="elasticsearch",
                score=1,
                rank=1,
                payload={"metric_name": "销售额"},
            )
        ],
        "filtered_table_results": [],
        "extra_context": [
            {
                "type": "metric_context",
                "suggested_expression": "SUM(fact_order.order_amount)",
            },
            {
                "type": "where_candidate",
                "column_id": "dim_region.region_name",
                "value": "华东",
            },
            {
                "type": "join_hint",
                "left_table": "fact_order",
                "right_table": "dim_region",
            },
        ],
        "merged_retrieval_results": MergedRetrievalResult([], [], [], [], []),
    }

    prompt = build_sql_generation_prompt(state)

    assert "查询华东地区销售额" in prompt
    assert "SUM(fact_order.order_amount)" in prompt
    assert "dim_region.region_name" in prompt
    assert "fact_order" in prompt


def test_parse_sql_generation_response_returns_sql():
    assert parse_sql_generation_response('{"sql": "SELECT 1", "reason": "test"}') == (
        "SELECT 1"
    )


def test_parse_sql_generation_response_rejects_invalid_json():
    with pytest.raises(ValueError):
        parse_sql_generation_response("not json")


def test_sql_generator_uses_chat_model():
    chat_model = FakeChatModel(
        '{"sql": "SELECT SUM(fact_order.order_amount) FROM fact_order", "reason": "ok"}'
    )
    generator = SqlGenerator(chat_model=chat_model)

    sql = generator.generate(
        {
            "question": "查询销售额",
            "filtered_metric_results": [],
            "filtered_table_results": [],
            "extra_context": [],
            "merged_retrieval_results": MergedRetrievalResult([], [], [], [], []),
        }
    )

    assert sql == "SELECT SUM(fact_order.order_amount) FROM fact_order"
    assert chat_model.messages is not None
