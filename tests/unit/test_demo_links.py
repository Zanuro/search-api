"""Reviewer-facing walkthroughs need to be reachable from the repository root."""

from pathlib import Path


def test_readme_links_each_recorded_journey():
    readme = Path("README.md").read_text()
    for name in ("search", "sample-data", "edge-cases", "error-recovery"):
        path = Path(f"docs/demos/{name}.mp4")
        assert f"]({path})" in readme
        with path.open("rb") as video:
            assert video.read(8)[4:] == b"ftyp"
