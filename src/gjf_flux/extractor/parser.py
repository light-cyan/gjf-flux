# pyright: strict

import re


def parse_gjf_sections(gjf_content: str) -> list[tuple[str, str, str, list[str], list[str]]]:
    """
    Parses a Gaussian .gjf file content into grouped sections.

    Returns:
        A list of tuples, where each tuple represents a Link1 job.
        Tuple structure: (directives, route, title, molecules_list, appendices_list)
    """
    results: list[tuple[str, str, str, list[str], list[str]]] = []

    link1_blocks: list[str] = re.split(
        r'\n\s*\n--Link1--\n', gjf_content, flags=re.IGNORECASE
    )

    for block in link1_blocks:
        if not block.strip():
            continue

        sub_blocks: list[str] = [b.strip() for b in re.split(
            r'\n\s*\n', block.strip()) if b.strip()]

        if not sub_blocks:
            continue

        first_block_lines: list[str] = sub_blocks[0].split('\n')
        directives_lines: list[str] = []
        route_lines: list[str] = []

        in_route_section = False

        for line in first_block_lines:
            if line.startswith('#') or in_route_section:
                in_route_section = True
                route_lines.append(line)
            else:
                directives_lines.append(line)

        directives_sec = '\n'.join(directives_lines)
        route_sec = ' '.join(route_lines)

        title_sec = sub_blocks[1] if len(sub_blocks) > 1 \
            else "Title Not Found"

        mol_blocks: list[str] = []
        app_blocks: list[str] = []

        for i in range(2, len(sub_blocks)):
            current_block = sub_blocks[i]

            parts: list[str] = current_block.split('\n')[0].strip().split()
            is_mol_block: bool = False
            if len(parts) >= 2 and len(parts) % 2 == 0:
                is_mol_block = all(
                    parts[i].lstrip('+-').isdigit() and parts[i+1].isdigit()
                    for i in range(0, len(parts), 2)
                )

            if is_mol_block:
                mol_blocks.append(current_block)
            else:
                app_blocks.append(current_block)

        results.append((directives_sec, route_sec,
                       title_sec, mol_blocks, app_blocks))

    return results


def extract_gjf_section(gjf_content: str, job_index: int, section_name: str) -> str:
    """
    Extracts a specific section from a Gaussian job.

    Args:
        gjf_content: The full content of the .gjf file.
        job_index: The 0-based index of the job (Link1 block) to extract from.
        section_name: Target section. Format: 'directives', 'route', 'title', 
                      'molecule[-x]', 'appendix[-x]'. 'x' is 0-based index.

    Returns:
        The requested section as a string.
    """
    jobs = parse_gjf_sections(gjf_content)

    if job_index < 0 or job_index >= len(jobs):
        raise IndexError(
            f"Job index {job_index} is out of range. Total jobs: {len(jobs)}"
        )

    job = jobs[job_index]

    name_parts: list[str] = section_name.split('-')
    base_name = name_parts[0]

    sub_index = int(name_parts[1]) if len(name_parts) > 1 else 0

    if base_name == 'directives':
        return job[0]
    elif base_name == 'route':
        return job[1]
    elif base_name == 'title':
        return job[2]
    elif base_name == 'molecule':
        mol_list: list[str] = job[3]
        if sub_index < 0 or sub_index >= len(mol_list):
            raise IndexError(f"Molecule index {sub_index} out of range.")
        return mol_list[sub_index]
    elif base_name == 'appendix':
        app_list: list[str] = job[4]
        if sub_index < 0 or sub_index >= len(app_list):
            raise IndexError(f"Appendix index {sub_index} out of range.")
        return app_list[sub_index]
    else:
        raise ValueError(
            f"Unknown section name: '{base_name}'. Valid options: directives, route, title, molecule, appendix."
        )
