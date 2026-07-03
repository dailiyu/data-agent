from functools import lru_cache
from pathlib import Path
from string import Formatter

from app.config import PROJECT_ROOT


PROMPT_ROOT = PROJECT_ROOT / "prompt"


@lru_cache(maxsize=32)
def load_prompt_template(prompt_name: str) -> str:
    path = PROMPT_ROOT / f"{prompt_name}.md"
    if not path.exists():
        raise ValueError(f"Prompt template not found: {path}")

    return path.read_text(encoding="utf-8")


def render_prompt(prompt_name: str, **variables: object) -> str:
    template = load_prompt_template(prompt_name)
    required_variables = {
        field_name
        for _, field_name, _, _ in Formatter().parse(template)
        if field_name
    }
    missing_variables = required_variables - variables.keys()
    if missing_variables:
        missing = ", ".join(sorted(missing_variables))
        raise ValueError(f"Missing prompt variables for {prompt_name}: {missing}")

    return template.format(**variables)
