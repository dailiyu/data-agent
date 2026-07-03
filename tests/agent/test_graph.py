from app.agent.graph import build_keyword_graph


class FakeKeywordExpander:
    def expand(self, question: str, extracted_keywords: list[str]) -> list[str]:
        assert question == "查询华东地区销售额"
        assert "销售额" in extracted_keywords
        return ["销售额", "成交金额"]


class BrokenKeywordExpander:
    def expand(self, question: str, extracted_keywords: list[str]) -> list[str]:
        raise ValueError("bad llm response")


def test_keyword_graph_runs_extract_expand_finalize():
    graph = build_keyword_graph(FakeKeywordExpander())

    result = graph.invoke({"question": "查询华东地区销售额"})

    assert "销售额" in result["extracted_keywords"]
    assert "成交金额" in result["expanded_keywords"]
    assert result["error"] is None


def test_keyword_graph_records_error_when_expansion_fails():
    graph = build_keyword_graph(BrokenKeywordExpander())

    result = graph.invoke({"question": "查询销售额"})

    assert result["error"] == "bad llm response"
    assert "expanded_keywords" not in result
