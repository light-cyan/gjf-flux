# pyright: strict

from typing_extensions import Self
from pathlib import Path
from typing import Any, Optional
from jinja2 import Environment, FileSystemLoader, Template

from .. import PACKAGE_ROOT

TEMPLATE_DIR: Path = PACKAGE_ROOT / "assets" / "templates"

# prevent whitespace accumulation from Jinja2 control structures.
ENV_JINJA2 = Environment(
    loader=FileSystemLoader(str(TEMPLATE_DIR)),
    trim_blocks=True,  # Removes the first newline after a block tag
    lstrip_blocks=True,  # Strips tabs and spaces from the start of a line to a block tag
    auto_reload=False
)


class Renderable:
    ext: Optional[str] = None
    template: Template

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        cls.template = ENV_JINJA2.get_template(f"{cls.__name__}.txt")

    def __init__(self,
                 content: Optional[str] = None,
                 **render_kwargs: Any
                 ) -> None:
        """
        If _raw_content is passed through load, rendering is skipped and it is processed directly;
        otherwise, a template file with the same name as the class is read from TEMPLATE_DIR and rendered using Jinja2.
        """
        if content is not None:
            self.content = content
        else:
            rendered_text = self.__class__.template.render(**render_kwargs)
            self.content = rendered_text

    @classmethod
    def load(cls,
             filepath: str | Path
             ) -> Self:
        """
        Directly read file with no format validation.
        """
        path: Path = Path(filepath)
        raw_content: str = path.read_text('utf-8')
        return cls(_raw_content=raw_content)

    def __str__(self) -> str:
        return self.content
