import pytest

from app.utils.prompt_loader import render_prompt


def test_render_prompt_loads_template():
    prompt = render_prompt(
        "keyword_expansion",
        question="查询销售额",
        extracted_keywords='["销售额"]',
    )

    assert "查询销售额" in prompt
    assert '["销售额"]' in prompt
    assert '{"keywords":' in prompt


def test_render_prompt_requires_known_template():
    with pytest.raises(ValueError, match="Prompt template not found"):
        render_prompt("missing_prompt")


def test_render_prompt_requires_variables():
    with pytest.raises(ValueError, match="Missing prompt variables"):
        render_prompt("keyword_expansion", question="查询销售额")
