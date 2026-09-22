"""Keep authored prose direct. Quoted source text and data are outside this gate."""
from __future__ import annotations

import re
from pathlib import Path

from scripts.check_no_em_dash import SKIP, TEXT, authored_files

WORDS = ("lever" + "age", "del" + "ve", "seam" + "less", "cutting" + " edge", "comprehen" + "sive",
         "state" + " of the art", "empo" + "wer", "unlo" + "ck", "ele" + "vate", "stream" + "line",
         "holi" + "stic", "syner" + "gy", "game" + " changing", "next" + " generation", "best" + " in class",
         "util" + "ize", "facil" + "itate", "in" + " today's", "it is" + " worth noting")
PATTERN = re.compile(r"\b(?:" + "|".join(re.escape(word) for word in WORDS) + r")(?:s|d|ing)?\b", re.I)


def check_text(text: str) -> bool:
    return PATTERN.search(text) is None


def check(root: Path) -> int:
    count = 0
    for path in authored_files(root):
        relative = path.relative_to(root)
        if not path.is_file() or path.suffix not in TEXT or any(part in SKIP for part in relative.parts):
            continue
        if relative.parts[0] in {"data", "results", "powerbi"} or "public" in relative.parts:
            continue
        if not check_text(path.read_text(encoding="utf-8")):
            raise ValueError(f"Authored vocabulary gate failed: {relative}")
        count += 1
    if not count:
        raise ValueError("No authored files were found")
    return count


if __name__ == "__main__":
    print(f"Checked {check(Path(__file__).resolve().parents[1])} files")
