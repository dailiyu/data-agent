from app.agent.keyword_extractor import extract_keywords


def test_extract_keywords_from_chinese_question():
    keywords = extract_keywords("查询华东地区销售额和订单量")

    assert "华东地区" in keywords or "华东" in keywords
    assert "销售额" in keywords
    assert "订单量" in keywords


def test_extract_keywords_keeps_english_field_and_date():
    keywords = extract_keywords("统计 fact_order.order_amount 在 2024-01 的销售额")

    assert "fact_order.order_amount" in keywords
    assert "2024-01" in keywords
    assert "销售额" in keywords


def test_extract_keywords_returns_empty_list_for_blank_question():
    assert extract_keywords("   ") == []
