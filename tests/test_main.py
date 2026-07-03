from fastapi.testclient import TestClient

from app.main import app


def test_index_returns_html():
    client = TestClient(app)

    response = client.get("/")

    assert response.status_code == 200
    assert "掌柜问数助手" in response.text


def test_chat_requires_question():
    client = TestClient(app)

    response = client.post("/api/chat", json={"question": "   "})

    assert response.status_code == 400
    assert response.json()["detail"] == "question is required"


def test_chat_returns_agent_response(monkeypatch):
    class FakeGraph:
        def invoke(self, state):
            return {
                "question": state["question"],
                "session_id": state["session_id"],
                "extracted_keywords": ["销售额"],
                "expanded_keywords": [],
                "generated_sql": "SELECT 1",
                "corrected_sql": "",
                "execution_result": [{"sales_amount": 1}],
                "final_answer": "销售额为 1。",
                "error": None,
            }

    monkeypatch.setattr("app.main.build_query_agent_graph", lambda: FakeGraph())
    client = TestClient(app)

    response = client.post(
        "/api/chat",
        json={"session_id": "test-session", "question": "查询销售额"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["session_id"] == "test-session"
    assert payload["final_answer"] == "销售额为 1。"
    assert payload["events"][-1]["type"] == "answer"


def test_chat_stream_returns_step_events(monkeypatch):
    class FakeGraph:
        def stream(self, state, stream_mode):
            assert stream_mode == "updates"
            assert state["session_id"] == "test-session"
            yield {
                "load_memory": {
                    "memory_turns": [],
                    "memory_context": "无历史会话。",
                }
            }
            yield {"resolve_question": {"resolved_question": state["question"]}}
            yield {
                "recognize_intent": {
                    "intent": "sql_query",
                    "intent_confidence": 0.9,
                    "intent_reason": "查询数据",
                }
            }
            yield {"extract_keywords": {"extracted_keywords": ["销售额"]}}
            yield {"generate_sql": {"generated_sql": "SELECT 1"}}
            yield {
                "generate_answer": {
                    "final_answer": "销售额为 1。",
                    "execution_result": [{"sales_amount": 1}],
                }
            }

    monkeypatch.setattr("app.main.build_query_agent_graph", lambda: FakeGraph())
    client = TestClient(app)

    response = client.post(
        "/api/chat/stream",
        json={"session_id": "test-session", "question": "查询销售额"},
    )

    assert response.status_code == 200
    lines = [line for line in response.text.splitlines() if line.strip()]
    assert '"type": "start"' in lines[0]
    assert any('"type": "memory"' in line for line in lines)
    assert any('"type": "resolved_question"' in line for line in lines)
    assert any('"type": "intent"' in line for line in lines)
    assert any('"type": "keywords"' in line for line in lines)
    assert any('"type": "sql"' in line for line in lines)
    assert any('"type": "answer"' in line for line in lines)
    assert '"type": "done"' in lines[-1]


def test_chat_stream_requires_question():
    client = TestClient(app)

    response = client.post("/api/chat/stream", json={"question": "   "})

    assert response.status_code == 400
    assert response.json()["detail"] == "question is required"


def test_reset_session_requires_session_id():
    client = TestClient(app)

    response = client.post("/api/session/reset", json={"session_id": "   "})

    assert response.status_code == 400
    assert response.json()["detail"] == "session_id is required"


def test_reset_session_returns_status(monkeypatch):
    called = {}

    def fake_reset(session_id):
        called["session_id"] = session_id

    monkeypatch.setattr("app.main.reset_session_memory", fake_reset)
    client = TestClient(app)

    response = client.post("/api/session/reset", json={"session_id": "s1"})

    assert response.status_code == 200
    assert response.json() == {"session_id": "s1", "status": "reset"}
    assert called["session_id"] == "s1"
