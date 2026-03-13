# pyright: strict

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import re
from typing import Dict, List, Literal, Optional, Sequence, Union, TypeAlias, cast
from .base import Renderable

Title: TypeAlias = str


class Directives(Renderable):
    """
    Represents the Link 0 commands (Directives) section of a Gaussian job.
    Accepts all directives via a dictionary.
    """

    def __init__(self,
                 directives: Optional[Dict[str, str]] = None,
                 _raw_content: Optional[str] = None
                 ) -> None:
        if _raw_content is not None:
            super().__init__(content=_raw_content)
        else:
            super().__init__(directives=directives)


def f() -> Literal[False]:
    return False


class Route(Renderable):
    """
    Represents the Route section (keywords starting with #) of a Gaussian job.
    Treats the line as a print level followed by a sequence of string tokens.
    """

    def __init__(self,
                 keywords: Optional[Sequence[str]] = None,
                 print_level: Literal['p', 'n', 't', ''] = "p",
                 _raw_content: Optional[str] = None
                 ) -> None:
        if _raw_content is not None:
            super().__init__(content=_raw_content)
        else:
            super().__init__(
                print_level=print_level,
                keywords=keywords
            )


@dataclass
class _BaseFragment:
    charge: int
    multi: int
    coords: List[str]


class MoleculeBlock(Renderable):
    """
    Represents the molecule specification block.
    The first line of the content is treated as the charge/multiplicity line,
    and immediately followed by the atomic coordinates.
    """

    def __init__(self,
                 charge_multi: Optional[List[int]] = None,
                 coordinates: Optional[List[str]] = None,
                 _raw_content: Optional[str] = None
                 ) -> None:
        if _raw_content is not None:
            super().__init__(content=_raw_content)
        else:
            super().__init__(
                charge_multi=charge_multi,
                coordinates=coordinates
            )

    @classmethod
    def merge(cls,
              filepaths: List[str | Path],
              as_fragment: bool,
              override_charge: Optional[int] = None,
              override_multi: Optional[int] = None
              ) -> "MoleculeBlock":
        """
        Linearly assembles multiple files describing molecule into a single MoleculeBlock.
        Loads each file from the provided paths and merges them according to the specified mode.
        """

        molecule_blocks: List[MoleculeBlock] = []
        for filepath in filepaths:
            path: Path = Path(filepath)
            if not path.exists():
                raise FileNotFoundError(
                    f"Cannot find file describing molecule for merge: {path}"
                )

            molecule_blocks.append(MoleculeBlock.load(path))

        return cls._merge(
            molecule_blocks=molecule_blocks,
            as_fragment=as_fragment,
            override_charge=override_charge,
            override_multi=override_multi
        )

    @classmethod
    def _merge(cls,
               molecule_blocks: Sequence[Union["MoleculeBlock", str]],
               as_fragment: bool,
               override_charge: Optional[int] = None,
               override_multi: Optional[int] = None
               ) -> "MoleculeBlock":
        all_fragments: List[_BaseFragment] = []
        for block in molecule_blocks:
            all_fragments.extend(cls._parse_into_base_fragments(str(block)))

        tot_c = override_charge if override_charge is not None \
            else cls._calculate_total_charge(all_fragments)
        tot_m = override_multi if override_multi is not None \
            else cls._calculate_total_multi(all_fragments)

        if as_fragment:
            return cls._merge_as_fragment(tot_c, tot_m, all_fragments)
        else:
            return cls._merge_as_single(tot_c, tot_m, all_fragments)

    @staticmethod
    def _calculate_total_charge(fragments: List[_BaseFragment]
                                ) -> int:
        return sum(f.charge for f in fragments)

    @staticmethod
    def _calculate_total_multi(fragments: List[_BaseFragment]
                               ) -> int:
        """
        Calculate total multiplicity assuming high-spin state (parallel spins):
        Total unpaired electrons + 1
        """
        total_unpaired_electrons = sum(f.multi - 1 for f in fragments)
        return total_unpaired_electrons + 1

    @staticmethod
    def _parse_into_base_fragments(block_str: str
                                   ) -> List[_BaseFragment]:
        lines = block_str.strip().splitlines()
        cm_line = lines[0]
        cm = [int(x) for x in cm_line.split()]
        coord_lines = lines[1:]

        if len(cm) == 2:
            clean_coords = [
                re.sub(r"\(Fragment=\d+\)", "", line, flags=re.IGNORECASE)
                for line in coord_lines
            ]
            return [_BaseFragment(charge=cm[0], multi=cm[1], coords=clean_coords)]

        frag_dict: Dict[int, List[str]] = defaultdict(list)
        for line in coord_lines:
            match = cast(re.Match[str], re.search(
                r"\(Fragment=(\d+)\)", line, re.IGNORECASE)
            )
            fid = int(match.group(1))
            clean_line = re.sub(
                r"\(Fragment=\d+\)", "", line, flags=re.IGNORECASE
            )
            frag_dict[fid].append(clean_line)

        fragments: List[_BaseFragment] = []
        sorted_fids = sorted(frag_dict.keys())
        for i, fid in enumerate(sorted_fids):
            c_idx = 2 + i * 2
            m_idx = c_idx + 1
            fragments.append(_BaseFragment(
                charge=cm[c_idx], multi=cm[m_idx], coords=frag_dict[fid])
            )

        return fragments

    @staticmethod
    def _merge_as_fragment(tot_c: int,
                           tot_m: int,
                           all_fragments: List[_BaseFragment]
                           ) -> "MoleculeBlock":

        charge_multi_list: List[int] = [tot_c, tot_m]
        merged_coords: List[str] = []
        for idx, frag in enumerate(all_fragments):
            frag_id = idx + 1
            charge_multi_list.extend([frag.charge, frag.multi])

            for line in frag.coords:
                tagged_line: str = re.sub(
                    r"^([a-zA-Z0-9\-]+)(.*)", rf"\g<1>(Fragment={frag_id})\g<2>", line
                )
                merged_coords.append(tagged_line)

        return MoleculeBlock(charge_multi=charge_multi_list, coordinates=merged_coords)

    @staticmethod
    def _merge_as_single(tot_c: int,
                         tot_m: int,
                         all_fragments: List[_BaseFragment]
                         ) -> "MoleculeBlock":

        single_merged_coords: List[str] = []
        for frag in all_fragments:
            single_merged_coords.extend(frag.coords)

        return MoleculeBlock(charge_multi=[tot_c, tot_m], coordinates=single_merged_coords)


class AppendixBlock(Renderable):
    """
    Internal container for managing and assembling Appendix components.
    """

    def __init__(self,
                 appendix_blocks: Optional[Sequence[Union["AppendixBlock", str]]] = None,
                 _raw_content: Optional[str] = None
                 ) -> None:
        if _raw_content is not None:
            super().__init__(content=_raw_content)
        else:
            apps_str: List[str] = []
            if appendix_blocks:
                for app in appendix_blocks:
                    cleaned_app: str = str(app).strip()
                    if cleaned_app:
                        apps_str.append(cleaned_app)

            super().__init__(appendices=apps_str)

    @classmethod
    def assemble(cls,
                 filepaths: List[str | Path]
                 ) -> "AppendixBlock":
        """
        Linearly assembles multiple appendix files into a single appendix file
        Directly reads, strips, and treats the content of each file as a block.
        """

        appendix_blocks: List[AppendixBlock] = []
        for filepath in filepaths:
            path: Path = Path(filepath)
            if not path.exists():
                raise FileNotFoundError(
                    f"Cannot find appendix file for assembly: {path}"
                )

            appendix_blocks.append(AppendixBlock.load(path))

        return cls(appendix_blocks=appendix_blocks)
