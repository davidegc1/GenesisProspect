from pathlib import Path
from icp.models import ICPProfile


def parse_icp_table(filepath: str | Path) -> list[ICPProfile]:
    """Parse the ICP_table.MD markdown file into structured profiles.

    The file is a pipe-delimited markdown table with columns:
    Categoria | Industria | Sub-industria | Keywords | ICP Score

    ICP Score column is ignored per user request.
    """
    filepath = Path(filepath)
    if not filepath.exists():
        raise FileNotFoundError(f"ICP table not found at {filepath}")

    profiles = []
    lines = filepath.read_text(encoding="utf-8").strip().splitlines()

    for i, line in enumerate(lines):
        line = line.strip()
        # Skip empty lines, header row, and separator row
        if not line or i == 0 or line.startswith("| ---") or line.startswith("| -"):
            continue

        # Split by pipe delimiter and strip whitespace
        parts = [p.strip() for p in line.split("|")]
        # Remove empty strings from leading/trailing pipes
        parts = [p for p in parts if p != ""]

        if len(parts) < 4:
            continue

        categoria = parts[0].strip()
        industria = parts[1].strip()
        sub_industria = parts[2].strip()
        keywords_raw = parts[3].strip()

        # Parse keywords (comma-separated)
        keywords = [k.strip() for k in keywords_raw.split(",") if k.strip()]

        if not categoria or not industria or not sub_industria or not keywords:
            continue

        profiles.append(ICPProfile(
            categoria=categoria,
            industria=industria,
            sub_industria=sub_industria,
            keywords=keywords,
        ))

    return profiles
