# pyright: strict

import sys
import argparse
from typing import List, Dict, Tuple, Callable, TypeAlias

from .assembler import Directives, Route, MoleculeBlock, AppendixBlock, TaskBlock, GauJob, Title
from .extractor import extract_gjf_section

CliFunction: TypeAlias = Callable[[List[str]], None]
CliFuncRegister: TypeAlias = Dict[str, Tuple[str, CliFunction]]


def _command2cli(register: CliFuncRegister,
                 commond: str,
                 help_text: str
                 ) -> Callable[..., Callable[[List[str]], None]]:

    def decorator(func: Callable[[List[str]], None]) -> Callable[[List[str]], None]:
        register[commond] = (help_text, func)
        return func

    return decorator


def _creat_desc_lines(title: str,
                      register: CliFuncRegister
                      ) -> str:
    desc_lines = [
        title, "\n"
        "Commands:"
    ]
    max_len = max(len(cmd) for cmd in register.keys())
    for cmd, (help_text, _) in register.items():
        desc_lines.append(f"  {cmd.ljust(max_len + 4)}{help_text}")

    return "\n".join(desc_lines)


MAIN_COMMANDS: Dict[str, Tuple[str, Callable[[List[str]], None]]] = {}


def main_cli() -> None:
    if len(sys.argv) > 1 and sys.argv[1] in MAIN_COMMANDS:
        command = sys.argv[1]
        remainder = sys.argv[2:]
        _, func = MAIN_COMMANDS[command]
        func(remainder)
        return

    parser = argparse.ArgumentParser(
        prog="gjf-flux",
        description=_creat_desc_lines(
            "gjf-flux: A tool for Gaussian job file assembly and extraction.",
            MAIN_COMMANDS
        ),
        formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("command",
                        choices=list(MAIN_COMMANDS.keys()),
                        help="The main operation to perform. "
                        )
    _args = parser.parse_args()


@_command2cli(MAIN_COMMANDS, "extract", "Extract a specific part of a .gjf file.")
def extract_cli(argv: List[str]) -> None:
    parser = argparse.ArgumentParser(
        prog="gjf-flux extract",
        description="Extract a specific part of a .gjf file."
    )
    parser.add_argument("section_name", type=str,
                        help="Target section. Format: 'directives', 'route', 'title', 'molecule[-x]', 'appendix[-x]'. 'x' is 0-based index.")
    parser.add_argument("filepath", type=str, metavar="FILE",
                        help="Path to the .gjf file.")
    parser.add_argument("--job_index", type=int, default=0,
                        help="The 0-based index of the job (Link1 block) to extract from. (default: %(default)s)")
    args = parser.parse_args(argv)

    extracted_content = extract_gjf_section(
        gjf_content=str(GauJob.load(args.filepath)),
        job_index=args.job_index,
        section_name=args.section_name
    )

    sys.stdout.write(extracted_content + "\n")


ASSEMBLE_COMMANDS: Dict[str, Tuple[str, Callable[[List[str]], None]]] = {}


@_command2cli(MAIN_COMMANDS, "assemble", "Assemble component blocks or merge full GauJobs.")
def assemble_cli(argv: List[str]) -> None:
    if len(argv) > 0 and argv[0] in ASSEMBLE_COMMANDS:
        command = argv[0]
        remainder = argv[1:]
        _, func = ASSEMBLE_COMMANDS[command]
        func(remainder)
        return

    parser = argparse.ArgumentParser(
        prog="gjf-flux assemble",
        description=_creat_desc_lines(
            "Assemble component blocks or merge full GauJobs.",
            MAIN_COMMANDS
        ),
        formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("command",
                        choices=list(ASSEMBLE_COMMANDS.keys()),
                        help="The specific component or task to assemble. "
                        )
    _args = parser.parse_args(argv)


@_command2cli(ASSEMBLE_COMMANDS, "directives", "Assemble Gaussian Link 0 Directives. (% commands)")
def assemble_directives_cli(argv: List[str]) -> None:
    example_text = (
        "Examples of universal arguments:\n"
        "  --chk FILE         Checkpoint file name\n"
        "  --mem SIZE         Memory requested\n"
        "  --nprocshared N    Number of shared processors\n"
        "  --nproc N          Number of processors\n"
        "  --rwf FILE         Read-write file path"
    )
    parser = argparse.ArgumentParser(
        prog="gjf-flux assemble directives",
        description="Assemble Gaussian Link 0 Directives. (% commands)",
        epilog=example_text,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    _args, unknown = parser.parse_known_args(argv)

    if len(unknown) == 0:
        parser.error(
            "No directives provided. Provide pairs like: --chk job.chk --mem 16GB --nprocshared 16"
        )
    if len(unknown) % 2 != 0:
        parser.error(
            "Malformed directives: expected '--key value' pairs, got an odd number of tokens. "
            "Example: --chk job.chk --mem 16GB --nprocshared 16"
        )

    parsed_dict: Dict[str, str] = {}
    for i in range(0, len(unknown), 2):
        raw_key = unknown[i]
        if not raw_key.startswith("-"):
            parser.error(
                f"Malformed directive key '{raw_key}'. Keys must start with '-' (e.g., --chk job.chk)"
            )
        key = raw_key.lstrip("-")
        if key == "":
            parser.error(
                "Malformed directive key: '-' or '--' is not a valid key")

        value = unknown[i + 1]
        parsed_dict[key] = value

    sys.stdout.write(str(
        Directives(directives=parsed_dict)
    ) + "\n")


@_command2cli(ASSEMBLE_COMMANDS, "route", "Assemble Gaussian Route section (# line).")
def assemble_route_cli(argv: List[str]) -> None:
    parser = argparse.ArgumentParser(
        prog="gjf-flux assemble route",
        description="Assemble Gaussian Route section (# line)."
    )
    parser.add_argument("keywords", type=str, nargs="+",
                        help="Gaussian keywords (e.g., Opt B3LYP). Use quotes for brackets: 'Opt(MaxCycle=100)'"
                        )
    parser.add_argument("-l", "--print_level",
                        choices=['p', 'n', 't', ''], default="p",
                        help="(default: %(default)s)"
                        )
    args = parser.parse_args(argv)

    sys.stdout.write(str(
        Route(keywords=args.keywords, print_level=args.print_level)
    ) + "\n")


@_command2cli(ASSEMBLE_COMMANDS, "molecules", "Merge multiple molecule files into a single MoleculeBlock.")
def assemble_molecules_cli(argv: List[str]) -> None:
    parser = argparse.ArgumentParser(
        prog="gjf-flux assemble molecule_block",
        description="Assemble a Gaussian molecule block by merging multiple files."
    )
    parser.add_argument("filepaths", type=str, nargs="+", metavar="FILE",
                        help="Paths to molecule fragment files. Each file MUST follow the Gaussian format: "
                        "the first line contains 'charge multiplicity', followed immediately by atomic coordinates."
                        )
    parser.add_argument("--as-fragment", dest="as_fragment",
                        action="store_true",
                        help="Merge files as fragments (assigns fragment numbers)."
                        )
    parser.add_argument("--charge", type=int, default=None, dest="override_charge",
                        help="Override total charge of the assembled molecule. (default: %(default)s)"
                        )
    parser.add_argument("--multi", type=int, default=None, dest="override_multi",
                        help="Override total spin multiplicity. (default: %(default)s)"
                        )
    args = parser.parse_args(argv)

    sys.stdout.write(
        str(MoleculeBlock.merge(
            filepaths=args.filepaths,
            as_fragment=args.as_fragment,
            override_charge=args.override_charge,
            override_multi=args.override_multi
        )) + "\n"
    )


@_command2cli(ASSEMBLE_COMMANDS, "appendices", "Linearly assemble multiple appendix files into a single block.")
def assemble_appendices_cli(argv: List[str]) -> None:
    parser = argparse.ArgumentParser(
        prog="gjf-flux assemble appendix_block",
        description="Assemble multiple appendix files into a single block."
    )
    parser.add_argument("filepaths", type=str, nargs="+", metavar="FILE",
                        help="Paths to appendix files (e.g., basis set definitions, ModRedundant commands)."
                        )
    args = parser.parse_args(argv)

    sys.stdout.write(str(
        AppendixBlock.assemble(filepaths=args.filepaths)
    ) + "\n")


@_command2cli(ASSEMBLE_COMMANDS, "job", "Assemble a complete Gaussian job (.gjf) from component files.")
def assemble_job_cli(argv: List[str]) -> None:
    parser = argparse.ArgumentParser(
        prog="gjf-flux assemble gaujob",
        description="Assemble a complete Gaussian job (.gjf) from component files."
    )
    parser.add_argument("--directives", required=True, type=str, metavar="FILE",
                        help="Path to file descriping Directives")
    parser.add_argument("--route", required=True, type=str, metavar="FILE",
                        help="Path to file descriping Route")
    parser.add_argument("--title", required=True, type=str,
                        help="Title string for the job")
    parser.add_argument("--molecule", required=True, type=str, nargs="+", metavar="FILE",
                        help="Path to file descriping Gaussian molecule block (If it is a task like transition state search, there will be more than one)")
    parser.add_argument("--appendices", required=False, type=str, nargs="+",  metavar="FILE",
                        help="Paths to appendix files (e.g., basis set definitions, ModRedundant commands) (optional)")
    args = parser.parse_args(argv)

    directives_obj = Directives.load(args.directives)
    route_obj = Route.load(args.route)
    title_obj = Title(args.title)
    molecule_objs = [MoleculeBlock.load(molFile)
                     for molFile in args.molecule]
    appendix_objs = [AppendixBlock.load(appFile)
                     for appFile in args.appendices] \
        if args.appendices else None

    sys.stdout.write(str(
        GauJob(
            [TaskBlock(
                directives=directives_obj,
                route=route_obj,
                title=title_obj,
                molecule_blocks=molecule_objs,
                appendix_blocks=appendix_objs
            )]
        )
    ) + "\n")


@_command2cli(ASSEMBLE_COMMANDS, "tasks", "Assemble multiple task files into a single complete GauJob.")
def assemble_tasks_cli(argv: List[str]) -> None:
    parser = argparse.ArgumentParser(
        prog="gjf-flux assemble",
        description="Assemble multiple task files into a single complete GauJob."
    )
    parser.add_argument("filepaths", type=str, nargs="+", metavar="FILE",
                        help="Paths to task files to assemble."
                        )
    args = parser.parse_args(argv)

    sys.stdout.write(str(
        GauJob.assemble(filepaths=args.filepaths)
    ) + "\n")
