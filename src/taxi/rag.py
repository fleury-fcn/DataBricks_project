"""Cut the project documentation into passages that a model can search and quote."""

from __future__ import annotations

import re
from typing import NamedTuple

MAX_CHARS = 1500


class Passage(NamedTuple):
    source: str
    title: str
    text: str


def split_markdown(source: str, content: str, max_chars: int = MAX_CHARS) -> list[Passage]:
    """One passage per section. A long section is cut between paragraphs, never inside one."""
    passages: list[Passage] = []
    page_title = ""
    for block in re.split(r"(?m)^(?=#{1,3} )", content):
        if not block.strip():
            continue
        heading = re.match(r"#{1,3} (.+)", block)
        section = heading.group(1).strip() if heading else ""
        body = block[heading.end() :].strip() if heading else block.strip()
        if block.startswith("# "):
            page_title = section
        title = page_title if section in ("", page_title) else f"{page_title} / {section}"
        current = ""
        for paragraph in re.split(r"\n\s*\n", body):
            if current and len(current) + len(paragraph) > max_chars:
                passages.append(Passage(source, title, current))
                current = ""
            current = f"{current}\n\n{paragraph}".strip()
        if current:
            passages.append(Passage(source, title, current))
    return passages
