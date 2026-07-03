from pathlib import Path
import json
from uuid import uuid4
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel

from app.agent.graph import build_query_agent_graph
from app.agent.memory import reset_session_memory
from app.config import PROJECT_ROOT


WEB_ROOT = PROJECT_ROOT / "app" / "web"

app = FastAPI(title="Data Agent")


class ChatRequest(BaseModel):
    question: str
    session_id: str | None = None


class SessionResetRequest(BaseModel):
    session_id: str


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    index_path = WEB_ROOT / "index.html"
    return HTMLResponse(index_path.read_text(encoding="utf-8"))


@app.post("/api/chat")
def chat(request: ChatRequest) -> dict[str, Any]:
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="question is required")

    session_id = _resolve_session_id(request.session_id)
    result = build_query_agent_graph().invoke(
        {"question": question, "session_id": session_id},
    )
    return _build_chat_response(result)


@app.post("/api/chat/stream")
def chat_stream(request: ChatRequest) -> StreamingResponse:
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="question is required")

    session_id = _resolve_session_id(request.session_id)
    return StreamingResponse(
        _stream_chat_events(question, session_id),
        media_type="application/x-ndjson",
    )


@app.post("/api/session/reset")
def reset_session(request: SessionResetRequest) -> dict[str, str]:
    session_id = request.session_id.strip()
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id is required")

    reset_session_memory(session_id)
    return {"session_id": session_id, "status": "reset"}


def _build_chat_response(state: dict[str, Any]) -> dict[str, Any]:
    final_sql = state.get("corrected_sql") or state.get("generated_sql") or ""
    execution_result = state.get("execution_result", [])
    final_answer = state.get("final_answer", "")
    events = [
        {
            "type": "memory",
            "title": "读取会话记忆",
            "data": {
                "turn_count": len(state.get("memory_turns", [])),
                "resolved_question": state.get("resolved_question", state.get("question", "")),
            },
        },
        {
            "type": "intent",
            "title": "识别意图",
            "data": {
                "intent": state.get("intent", ""),
                "confidence": state.get("intent_confidence", 0),
                "reason": state.get("intent_reason", ""),
            },
        },
        {
            "type": "keywords",
            "title": "关键词",
            "data": {
                "extracted": state.get("extracted_keywords", []),
                "expanded": state.get("expanded_keywords", []),
            },
        },
        {
            "type": "retrieval",
            "title": "召回摘要",
            "data": _build_retrieval_summary(state),
        },
        {
            "type": "sql",
            "title": "SQL",
            "data": {
                "generated_sql": state.get("generated_sql", ""),
                "corrected_sql": state.get("corrected_sql", ""),
                "final_sql": final_sql,
                "validation_error": state.get("sql_validation_error"),
            },
        },
        {
            "type": "execution",
            "title": "执行结果",
            "data": {
                "rows": execution_result,
                "error": state.get("error"),
            },
        },
        {
            "type": "answer",
            "title": "回答",
            "data": {
                "answer": final_answer,
            },
        },
    ]
    return {
        "session_id": state.get("session_id", ""),
        "question": state.get("question", ""),
        "resolved_question": state.get("resolved_question", state.get("question", "")),
        "generated_sql": state.get("generated_sql", ""),
        "corrected_sql": state.get("corrected_sql", ""),
        "execution_result": execution_result,
        "final_answer": final_answer,
        "intent": state.get("intent", ""),
        "events": events,
    }


def _stream_chat_events(question: str, session_id: str):
    graph = build_query_agent_graph()
    state: dict[str, Any] = {"question": question, "session_id": session_id}
    yield _json_line(
        {
            "type": "start",
            "title": "开始",
            "data": {"question": question, "session_id": session_id},
        }
    )

    for update in graph.stream(state, stream_mode="updates"):
        node_name, node_update = next(iter(update.items()))
        state.update(node_update)
        event = _build_stream_event(node_name, state)
        if event is not None:
            yield _json_line(event)

    yield _json_line(
        {
            "type": "done",
            "title": "完成",
            "data": _build_chat_response(state),
        }
    )


def _json_line(payload: dict[str, Any]) -> str:
    return json.dumps(_jsonable(payload), ensure_ascii=False) + "\n"


def _resolve_session_id(session_id: str | None) -> str:
    if session_id and session_id.strip():
        return session_id.strip()

    return uuid4().hex


def _build_stream_event(node_name: str, state: dict[str, Any]) -> dict[str, Any] | None:
    event_builders = {
        "load_memory": lambda: {
            "type": "memory",
            "title": "读取会话记忆",
            "data": {
                "turn_count": len(state.get("memory_turns", [])),
            },
        },
        "resolve_question": lambda: {
            "type": "resolved_question",
            "title": "补全追问",
            "data": {
                "question": state.get("question", ""),
                "resolved_question": state.get("resolved_question", ""),
            },
        },
        "recognize_intent": lambda: {
            "type": "intent",
            "title": "识别意图",
            "data": {
                "intent": state.get("intent", ""),
                "confidence": state.get("intent_confidence", 0),
                "reason": state.get("intent_reason", ""),
            },
        },
        "extract_keywords": lambda: {
            "type": "keywords",
            "title": "抽取关键词",
            "data": {
                "extracted": state.get("extracted_keywords", []),
                "expanded": state.get("expanded_keywords", []),
            },
        },
        "retrieve_field_info": lambda: {
            "type": "retrieve_field_info",
            "title": "召回字段信息",
            "data": [_item_label(item) for item in state.get("field_info_results", [])[:8]],
        },
        "retrieve_metric_info": lambda: {
            "type": "retrieve_metric_info",
            "title": "召回指标信息",
            "data": [_item_label(item) for item in state.get("metric_info_results", [])[:8]],
        },
        "retrieve_field_values": lambda: {
            "type": "retrieve_field_values",
            "title": "召回字段取值",
            "data": [_item_label(item) for item in state.get("field_value_results", [])],
        },
        "merge_retrieval_info": lambda: {
            "type": "retrieval",
            "title": "合并召回信息",
            "data": _build_retrieval_summary(state),
        },
        "filter_metric_info": lambda: {
            "type": "filter_metric_info",
            "title": "过滤指标信息",
            "data": [_item_label(item) for item in state.get("filtered_metric_results", [])],
        },
        "filter_table_info": lambda: {
            "type": "filter_table_info",
            "title": "过滤表格信息",
            "data": [_item_label(item) for item in state.get("filtered_table_results", [])[:10]],
        },
        "add_extra_context": lambda: {
            "type": "extra_context",
            "title": "增加额外上下文",
            "data": state.get("extra_context", []),
        },
        "generate_sql": lambda: {
            "type": "sql",
            "title": "生成 SQL",
            "data": {
                "generated_sql": state.get("generated_sql", ""),
                "corrected_sql": state.get("corrected_sql", ""),
                "final_sql": state.get("corrected_sql") or state.get("generated_sql", ""),
                "validation_error": state.get("sql_validation_error"),
                "error": state.get("error"),
            },
        },
        "validate_sql": lambda: {
            "type": "validate_sql",
            "title": "校验 SQL",
            "data": {
                "validation_error": state.get("sql_validation_error"),
            },
        },
        "correct_sql": lambda: {
            "type": "correct_sql",
            "title": "校正 SQL",
            "data": {
                "corrected_sql": state.get("corrected_sql", ""),
                "validation_error": state.get("sql_validation_error"),
                "error": state.get("error"),
            },
        },
        "execute_sql": lambda: {
            "type": "execution",
            "title": "执行 SQL",
            "data": {
                "rows": state.get("execution_result", []),
                "error": state.get("error"),
            },
        },
        "generate_answer": lambda: {
            "type": "answer",
            "title": "生成回答",
            "data": {
                "answer": state.get("final_answer", ""),
                "error": state.get("error"),
            },
        },
        "generate_direct_answer": lambda: {
            "type": "answer",
            "title": "直接回答",
            "data": {
                "answer": state.get("final_answer", ""),
                "error": state.get("error"),
            },
        },
        "save_memory": lambda: {
            "type": "memory_saved",
            "title": "写入会话记忆",
            "data": {
                "turn_count": len(state.get("memory_turns", [])) + 1,
            },
        },
    }
    builder = event_builders.get(node_name)
    if builder is None:
        return None

    return builder()


def _build_retrieval_summary(state: dict[str, Any]) -> dict[str, Any]:
    merged_results = state.get("merged_retrieval_results")
    if merged_results is None:
        return {"metrics": [], "columns": [], "field_values": []}

    return {
        "metrics": [_item_label(item) for item in merged_results.metrics],
        "columns": [_item_label(item) for item in merged_results.columns[:8]],
        "field_values": [_item_label(item) for item in merged_results.field_values],
    }


def _item_label(item: Any) -> str:
    payload = item.payload
    if item.item_type == "metric":
        return payload.get("metric_name") or payload.get("metric_id") or item.id
    if item.item_type == "field_value":
        return f"{payload.get('column_id')} = {payload.get('value')}"

    return payload.get("column_id") or payload.get("table_id") or item.id


def _jsonable(value: Any) -> Any:
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if isinstance(value, list):
        return [_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}

    return value
