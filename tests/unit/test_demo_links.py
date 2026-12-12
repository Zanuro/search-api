"""Reviewer-facing walkthroughs need to be reachable from the repository root."""

from pathlib import Path


def test_readme_links_each_recorded_journey():
    readme = Path("README.md").read_text()
    clips = set(Path("docs/demos").glob("*.mp4"))
    required = {"advisor-review", "search", "sample-data", "edge-cases", "error-recovery"}
    assert required <= {path.stem for path in clips}
    for path in clips:
        assert f"]({path})" in readme
        with path.open("rb") as video:
            assert video.read(8)[4:] == b"ftyp"
