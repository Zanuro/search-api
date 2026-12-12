"""Every relative link in the README and docs/ resolves to a file and, if anchored, a heading.

Reviewers navigate the submission through these links, so a renamed report or a reworded
decision heading must fail the build instead of leaving a dead link. External URLs are not
fetched (unit tests never hit the network).
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

_FENCE = re.compile(r"^\s*(```|~~~)")
_INLINE_CODE = re.compile(r"`[^`]*`")
_LINK = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
_HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*#*\s*$")
_MARKDOWN_LINK_TEXT = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_EXTERNAL = ("http://", "https://", "mailto:")


def _prose_lines(text: str) -> list[tuple[int, str]]:
    """Numbered lines outside fenced code blocks, so example commands are not read as links."""
    lines, in_fence = [], False
    for number, line in enumerate(text.splitlines(), start=1):
        if _FENCE.match(line):
            in_fence = not in_fence
        elif not in_fence:
            lines.append((number, line))
    return lines


def github_anchor(heading: str) -> str:
    """The id GitHub gives a heading: lower case, punctuation dropped, spaces to hyphens."""
    text = _MARKDOWN_LINK_TEXT.sub(r"\1", heading).strip().lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def anchors(path: Path) -> set[str]:
    """Every heading id in a markdown file, with GitHub's -1, -2 suffixes for repeats."""
    seen: dict[str, int] = {}
    ids = set()
    for _, line in _prose_lines(path.read_text()):
        match = _HEADING.match(line)
        if not match:
            continue
        anchor = github_anchor(match.group(1))
        count = seen.get(anchor, 0)
        seen[anchor] = count + 1
        ids.add(anchor if count == 0 else f"{anchor}-{count}")
    return ids


def broken_links(path: Path) -> list[str]:
    """`file:line: target` for each relative link whose file or heading anchor does not exist."""
    broken, name = [], path.relative_to(ROOT) if path.is_relative_to(ROOT) else path.name
    for number, line in _prose_lines(path.read_text()):
        for target in _LINK.findall(_INLINE_CODE.sub("", line)):
            if target.startswith(_EXTERNAL):
                continue
            file_part, _, anchor = target.partition("#")
            resolved = (path.parent / file_part).resolve() if file_part else path
            if not resolved.exists():
                broken.append(f"{name}:{number}: {target} (no such file)")
            elif anchor and resolved.suffix == ".md" and anchor not in anchors(resolved):
                broken.append(f"{name}:{number}: {target} (no such heading)")
    return broken


def reviewer_docs() -> list[Path]:
    return [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]


def test_checker_reports_a_missing_file_and_a_missing_heading(tmp_path):
    (tmp_path / "target.md").write_text("# Rate limits and the document cap\n")
    page = tmp_path / "page.md"
    page.write_text(
        "[ok](target.md#rate-limits-and-the-document-cap) [self](#intro)\n"
        "# Intro\n"
        "[gone](missing.md) [renamed](target.md#rate-limits)\n"
        "```\n[in code](nowhere.md)\n```\n"
        "`[inline](nowhere.md)` [web](https://example.com/x.md)\n"
    )

    assert broken_links(page) == [
        "page.md:3: missing.md (no such file)",
        "page.md:3: target.md#rate-limits (no such heading)",
    ]


def test_anchor_matches_github_for_decision_and_endpoint_headings():
    assert (
        github_anchor("D-057 Name path parameters after the resource they identify")
        == "d-057-name-path-parameters-after-the-resource-they-identify"
    )
    assert github_anchor("`POST /clients` — create a client") == "post-clients--create-a-client"


def test_every_relative_link_in_readme_and_docs_resolves():
    broken = [entry for path in reviewer_docs() for entry in broken_links(path)]

    assert broken == []


def test_the_models_page_is_checked_and_linked_from_the_readme_and_walkthrough():
    # TASK-050: every model tried is listed in one findable page, not only in eval reports.
    models = ROOT / "docs" / "models.md"

    assert models in reviewer_docs()
    assert "](docs/models.md" in (ROOT / "README.md").read_text()
    assert "](models.md" in (ROOT / "docs" / "walkthrough.md").read_text()
