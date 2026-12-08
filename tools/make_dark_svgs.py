#!/usr/bin/env python3
"""Generate dark-theme SVG illustrations from light-theme ones (DESIGN.md §6.1, §6.3).

Replaces light-theme palette hex values with their exact dark-theme counterparts
from DESIGN.md §2. Run after editing any file in `mobile/assets/illustrations/`.
"""

from __future__ import annotations

import re
from pathlib import Path

LIGHT_TO_DARK: dict[str, str] = {
    "#FAF6EF": "#121715",  # paper
    "#FFFDF8": "#1A211F",  # surface
    "#F0E9DC": "#232C29",  # surfaceAlt
    "#1E2A28": "#EAF0EC",  # ink
    "#4A5754": "#B7C4BE",  # inkSoft
    "#8A7F6C": "#6B7873",  # outline
    "#17594F": "#7FD1BF",  # primary
    "#FFFFFF": "#08241F",  # onPrimary
    "#D6EBE4": "#1F3A35",  # primarySoft
    "#A8532F": "#E09A78",  # accentClay
    "#E3A93B": "#E3B65A",  # accentSun
    "#B3261E": "#FFB4AB",  # error
    "#2F4F7F": "#9DB8E3",  # doctor
    "#566428": "#B5C77A",  # caretaker
}

_HEX_RE = re.compile(r"#[0-9A-Fa-f]{6}")


def convert_svg(svg_text: str) -> str:
    """Map every light-theme hex token in `svg_text` to its dark-theme token."""

    def _replace(match: re.Match[str]) -> str:
        token = match.group(0).upper()
        return LIGHT_TO_DARK.get(token, token)

    return _HEX_RE.sub(_replace, svg_text)


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    src_dir = repo_root / "mobile" / "assets" / "illustrations"
    dst_dir = repo_root / "mobile" / "assets" / "illustrations_dark"
    dst_dir.mkdir(parents=True, exist_ok=True)

    count = 0
    for svg_path in sorted(src_dir.glob("*.svg")):
        converted = convert_svg(svg_path.read_text(encoding="utf-8"))
        (dst_dir / svg_path.name).write_text(converted, encoding="utf-8", newline="\n")
        count += 1
    print(f"Generated {count} dark illustrations in {dst_dir}")


if __name__ == "__main__":
    main()
