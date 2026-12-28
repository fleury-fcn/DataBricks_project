from taxi.rag import split_markdown

PAGE = """# Quality rules

Intro.

## Quarantine

First paragraph.

Second paragraph.
"""


def test_each_section_becomes_a_passage_with_its_path():
    passages = split_markdown("rules.md", PAGE)
    assert [p.title for p in passages] == ["Quality rules", "Quality rules / Quarantine"]
    assert passages[1].text == "First paragraph.\n\nSecond paragraph."


def test_a_long_section_is_cut_between_paragraphs():
    passages = split_markdown("rules.md", PAGE, max_chars=20)
    assert [p.text for p in passages] == ["Intro.", "First paragraph.", "Second paragraph."]


def test_nothing_is_lost():
    words = {w for w in PAGE.replace("#", "").split()}
    found = " ".join(f"{p.title} {p.text}" for p in split_markdown("rules.md", PAGE, max_chars=20)).split()
    assert words <= set(found)
