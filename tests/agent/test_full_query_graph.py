from app.agent.graph import build_query_agent_graph, get_query_agent_graph_mermaid
from app.agent.memory import ConversationTurn, memory_store
from app.agent.retrieval import RetrievalItem


def test_query_agent_graph_contains_blank_nodes():
    mermaid = get_query_agent_graph_mermaid()

    expected_nodes = [
        "load_memory",
        "resolve_question",
        "recognize_intent",
        "extract_keywords",
        "retrieve_field_info",
        "retrieve_metric_info",
        "retrieve_field_values",
        "merge_retrieval_info",
        "filter_metric_info",
        "filter_table_info",
        "add_extra_context",
        "generate_sql",
        "validate_sql",
        "correct_sql",
        "execute_sql",
        "generate_answer",
        "generate_direct_answer",
        "save_memory",
    ]
    for node in expected_nodes:
        assert node in mermaid


def test_query_agent_graph_runs_pipeline_with_retrieval(monkeypatch):
    field_item = RetrievalItem(
        id="column:fact_order.order_amount",
        item_type="column",
        source="field_info",
        retriever="elasticsearch",
        score=1,
        rank=1,
    )
    metric_item = RetrievalItem(
        id="metric:sales_amount",
        item_type="metric",
        source="metric_info",
        retriever="elasticsearch",
        score=1,
        rank=1,
        payload={
            "metric_id": "sales_amount",
            "metric_name": "销售额",
            "relevant_columns": ["fact_order.order_amount"],
        },
    )
    value_item = RetrievalItem(
        id="value:dim_region.region_name:华东",
        item_type="field_value",
        source="field_value",
        retriever="elasticsearch",
        score=1,
        rank=1,
        payload={
            "column_id": "dim_region.region_name",
            "table_id": "dim_region",
            "value": "华东",
        },
    )

    monkeypatch.setattr(
        "app.agent.graph.retrieve_field_info",
        lambda keywords: [field_item],
    )
    monkeypatch.setattr(
        "app.agent.graph.retrieve_metric_info",
        lambda keywords: [metric_item],
    )
    monkeypatch.setattr(
        "app.agent.graph.retrieve_field_values",
        lambda keywords: [value_item],
    )
    monkeypatch.setattr(
        "app.agent.graph.generate_sql",
        lambda state: "SELECT SUM(fact_order.order_amount) FROM fact_order",
    )
    monkeypatch.setattr(
        "app.agent.graph.execute_sql_query",
        lambda sql: [{"sales_amount": 100}],
    )
    monkeypatch.setattr(
        "app.agent.graph.generate_answer",
        lambda state: "销售额为 100。",
    )

    graph = build_query_agent_graph()

    result = graph.invoke({"question": "查询华东地区销售额"})

    assert "销售额" in result["extracted_keywords"]
    assert result["field_info_results"] == [field_item]
    assert result["metric_info_results"] == [metric_item]
    assert result["field_value_results"] == [value_item]
    assert result["merged_retrieval_results"].metrics[0].id == "metric:sales_amount"
    assert result["merged_retrieval_results"].field_values[0].id == (
        "value:dim_region.region_name:华东"
    )
    assert result["filtered_metric_results"][0].id == "metric:sales_amount"
    assert "column:fact_order.order_amount" in {
        item.id for item in result["filtered_table_results"]
    }
    assert "column:dim_region.region_name" in {
        item.id for item in result["filtered_table_results"]
    }
    assert result["extra_context"]
    assert result["generated_sql"] == (
        "SELECT SUM(fact_order.order_amount) FROM fact_order"
    )
    assert result["sql_validation_error"] is None
    assert result["execution_result"] == [{"sales_amount": 100}]
    assert result["final_answer"] == "销售额为 100。"
    assert result["memory_saved"] is True


def test_query_agent_graph_corrects_invalid_sql(monkeypatch):
    monkeypatch.setattr("app.agent.graph.retrieve_field_info", lambda keywords: [])
    monkeypatch.setattr("app.agent.graph.retrieve_metric_info", lambda keywords: [])
    monkeypatch.setattr("app.agent.graph.retrieve_field_values", lambda keywords: [])
    monkeypatch.setattr("app.agent.graph.generate_sql", lambda state: "DELETE FROM x")
    monkeypatch.setattr("app.agent.graph.correct_sql", lambda state: "SELECT 1")
    monkeypatch.setattr("app.agent.graph.execute_sql_query", lambda sql: [{"ok": 1}])
    monkeypatch.setattr("app.agent.graph.generate_answer", lambda state: "已修正并执行。")

    result = build_query_agent_graph().invoke({"question": "查询测试销售额"})

    assert result["generated_sql"] == "DELETE FROM x"
    assert result["corrected_sql"] == "SELECT 1"
    assert result["sql_validation_error"] is None
    assert result["execution_result"] == [{"ok": 1}]
    assert result["final_answer"] == "已修正并执行。"


def test_query_agent_graph_routes_metadata_query_without_sql(monkeypatch):
    monkeypatch.setattr("app.agent.graph.retrieve_field_info", lambda keywords: [])
    monkeypatch.setattr("app.agent.graph.generate_sql", lambda state: "SELECT 1")
    monkeypatch.setattr("app.agent.graph.generate_direct_answer", lambda state: "这是指标解释问题。")

    result = build_query_agent_graph().invoke({"question": "销售额是什么意思"})

    assert result["intent"] == "metadata_query"
    assert result["final_answer"]
    assert "generated_sql" not in result


def test_query_agent_graph_routes_chitchat_without_retrieval(monkeypatch):
    monkeypatch.setattr("app.agent.graph.retrieve_field_info", lambda keywords: [])
    monkeypatch.setattr("app.agent.graph.generate_direct_answer", lambda state: "你好。")

    result = build_query_agent_graph().invoke({"question": "你好"})

    assert result["intent"] == "chitchat"
    assert result["final_answer"]
    assert "field_info_results" not in result


def test_query_agent_graph_answers_user_name_from_memory(monkeypatch):
    memory_store.reset("name-session")
    memory_store.append(
        "name-session",
        ConversationTurn(
            question="我叫小明",
            resolved_question="我叫小明",
            intent="chitchat",
            final_sql="",
            final_answer="你好小明。",
        ),
    )

    def fake_generate_direct_answer(state):
        assert "我叫小明" in state["memory_context"]
        return "你叫小明。"

    monkeypatch.setattr("app.agent.graph.generate_direct_answer", fake_generate_direct_answer)
    graph = build_query_agent_graph()
    result = graph.invoke(
        {"session_id": "name-session", "question": "我叫什么"}
    )

    assert result["final_answer"] == "你叫小明。"
    memory_store.reset("name-session")
