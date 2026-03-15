# pyright: strict

from pathlib import Path
from typing import List, Optional, Sequence
from .base import Renderable

from .components import Directives, Route, Title, MoleculeBlock, AppendixBlock


class TaskBlock(Renderable):
    """
    Mid-level and Internal container representing a single computational task.
    Assembles Directives, Route, Title, MoleculeBlock, and AppendixBlock.
    """

    def __init__(self,
                 directives: Optional[Directives | str] = None,
                 route: Optional[Route | str] = None,
                 title: Optional[Title] = None,
                 molecule_blocks: Optional[Sequence[MoleculeBlock | str]] = None,
                 appendix_blocks: Optional[Sequence[AppendixBlock | str]] = None,
                 _raw_content: Optional[str] = None
                 ) -> None:
        if _raw_content is not None:
            super().__init__(content=_raw_content)
        else:
            if any(attr is None for attr in [directives, route, title, molecule_blocks]):
                raise ValueError(
                    "One or more necessary component for forming the GauJobFile is missing"
                )

            super().__init__(
                directives=str(directives).strip(),
                route=str(route).strip(),
                title=str(title).strip(),
                molecule_block="\n\n".join(
                    [str(block).strip() for block in molecule_blocks or []]
                ),
                appendix_block="\n\n".join(
                    [str(block).strip() for block in appendix_blocks]
                ) if appendix_blocks else ""
            )


class GauJob(Renderable):
    """
    Top-level container for a Gaussian Job. Can be a single task or multiple tasks linked by '--Link1--'.
    """

    def __init__(self,
                 task_blocks: Optional[Sequence[TaskBlock | str]] = None,
                 _raw_content: Optional[str] = None
                 ) -> None:
        if _raw_content is not None:
            super().__init__(content=_raw_content)
        else:
            blocks_str: List[str] = []
            if task_blocks:
                for tb in task_blocks:
                    blocks_str.append(str(tb).strip())

            super().__init__(task_blocks=blocks_str)

    @classmethod
    def assemble(cls,
                 filepaths: List[str | Path]
                 ) -> "GauJob":
        """
        Linearly assembles multiple files (.gjf) into a single multi-step job. 
        Directly reads, strips, and treats each file's content as a block. 
        """

        task_blocks: List[TaskBlock] = []
        for filepath in filepaths:
            path: Path = Path(filepath)
            if not path.exists():
                raise FileNotFoundError(
                    f"Cannot find job file for assembly: {path}"
                )

            task_blocks.append(TaskBlock.load(path))

        return cls(task_blocks=task_blocks)
