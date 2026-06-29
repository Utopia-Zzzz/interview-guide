"""Prompt template loader using Jinja2.

Templates are stored in app/prompts/ with .j2 extension.
Mirrors Java StringTemplate prompt loading from resources/prompts/*.st.
"""

from pathlib import Path

from jinja2 import Environment, FileSystemLoader

_prompt_env = Environment(
    loader=FileSystemLoader(Path(__file__).parent.parent / "prompts"),
    autoescape=False,
)


def render_prompt(template_name: str, **kwargs) -> str:
    """加载并渲染 Jinja2 prompt 模板.

    模板路径: app/prompts/{template_name}.j2

    Example:
        render_prompt("resume/analysis_system", resume_text="...")
    """
    template = _prompt_env.get_template(f"{template_name}.j2")
    return template.render(**kwargs)
