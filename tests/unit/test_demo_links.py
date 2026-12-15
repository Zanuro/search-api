"""Reviewer-facing walkthroughs need to be reachable from the repository root."""

import re
from pathlib import Path


def test_readme_links_each_recorded_journey():
    readme = Path("README.md").read_text()
    clips = set(Path("docs/demos").glob("*.mp4"))
    required = {
        "local-start",
        "file-upload",
        "pdf-samples",
        "precise-search",
        "swagger",
        "advisor-review",
        "client-search",
        "pdf-citations",
        "meeting-prep",
        "namesake-search",
        "evidence-update",
        "scoped-pdf",
        "search",
        "sample-data",
        "edge-cases",
        "error-recovery",
    }
    assert required <= {path.stem for path in clips}
    for path in clips:
        assert f"]({path})" in readme
        with path.open("rb") as video:
            assert video.read(8)[4:] == b"ftyp"


def test_offline_playlist_links_every_clip_once():
    gallery = Path("docs/demos/index.html")
    links = re.findall(r'href="([^"]+\.mp4)"', gallery.read_text())
    assert sorted(links) == sorted(p.name for p in gallery.parent.glob("*.mp4"))
    assert str(gallery) in Path("README.md").read_text()
