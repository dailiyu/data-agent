from app.agent.memory import (
    ConversationMemoryStore,
    ConversationTurn,
    build_memory_context,
    build_conversation_turn,
    build_session_facts,
)
from app.agent.retrieval import MergedRetrievalResult, RetrievalItem


def test_memory_store_keeps_latest_turns():
    store = ConversationMemoryStore(max_turns=2)

    store.append("s1", ConversationTurn("q1", "q1", "sql_query", "SELECT 1", "a1"))
    store.append("s1", ConversationTurn("q2", "q2", "sql_query", "SELECT 2", "a2"))
    store.append("s1", ConversationTurn("q3", "q3", "sql_query", "SELECT 3", "a3"))

    turns = store.load("s1")

    assert [turn.question for turn in turns] == ["q2", "q3"]


def test_memory_store_reset_removes_session():
    store = ConversationMemoryStore()
    store.append("s1", ConversationTurn("q1", "q1", "sql_query", "SELECT 1", "a1"))

    store.reset("s1")

    assert store.load("s1") == []


def test_build_memory_context_summarizes_turns():
    context = build_memory_context(
        [
            {
                "question": "查询华东销售额",
                "resolved_question": "查询华东地区销售额",
                "intent": "sql_query",
                "metrics": ["销售额"],
                "columns": ["fact_order.order_amount"],
                "field_values": ["dim_region.region_name=华东"],
                "final_sql": "SELECT 1",
                "final_answer": "销售额为 1。",
            }
        ]
    )

    assert "查询华东地区销售额" in context
    assert "销售额" in context
    assert "dim_region.region_name=华东" in context


def test_build_conversation_turn_extracts_compact_state():
    metric = RetrievalItem(
        id="metric:sales_amount",
        item_type="metric",
        source="metric_info",
        retriever="elasticsearch",
        score=1,
        rank=1,
        payload={"metric_name": "销售额"},
    )
    column = RetrievalItem(
        id="column:fact_order.order_amount",
        item_type="column",
        source="field_info",
        retriever="elasticsearch",
        score=1,
        rank=1,
        payload={"column_id": "fact_order.order_amount"},
    )
    field_value = RetrievalItem(
        id="value:dim_region.region_name:华东",
        item_type="field_value",
        source="field_value",
        retriever="elasticsearch",
        score=1,
        rank=1,
        payload={"column_id": "dim_region.region_name", "value": "华东"},
    )

    turn = build_conversation_turn(
        {
            "question": "那华东呢",
            "resolved_question": "查询华东地区销售额",
            "intent": "sql_query",
            "generated_sql": "SELECT 1",
            "final_answer": "销售额为 1。",
            "filtered_metric_results": [metric],
            "filtered_table_results": [column],
            "merged_retrieval_results": MergedRetrievalResult(
                metrics=[metric],
                columns=[column],
                field_values=[field_value],
                tables=[],
                all_items=[metric, column, field_value],
            ),
        }
    )

    assert turn.metrics == ["销售额"]
    assert turn.columns == ["fact_order.order_amount"]
    assert turn.field_values == ["dim_region.region_name=华东"]


def test_build_session_facts_reads_user_name():
    facts = build_session_facts(
        "我叫什么名字",
        [
            {
                "question": "我叫什么",
                "resolved_question": "我叫什么",
            },
            {
                "question": "我叫小明",
                "resolved_question": "我叫小明",
            }
        ],
    )

    assert facts == {"asked_fact": "user_name", "user_name": "小明"}


def test_build_session_facts_handles_unknown_user_name():
    facts = build_session_facts("我叫什么", [])

    assert facts == {"asked_fact": "user_name", "user_name": None}
