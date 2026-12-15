"""Render the overview and detailed flows in Chromium, then exercise the offline playlist."""

import re
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright


def diagrams(page: Page) -> None:
    page.route("https://**", lambda route: route.abort())
    page.add_script_tag(path="build/readme/node_modules/mermaid/dist/mermaid.min.js")
    page.evaluate("mermaid.initialize({startOnLoad: false})")
    for path in ["README.md", "docs/architecture.md", "docs/walkthrough.md"]:
        blocks = re.findall(r"```mermaid\n(.*?)\n```", Path(path).read_text(), re.DOTALL)
        assert blocks, f"No diagrams in {path}"
        for index, block in enumerate(blocks):
            page.evaluate(
                """async source => {
                    document.body.replaceChildren();
                    const diagram = document.createElement('div');
                    diagram.textContent = source;
                    document.body.append(diagram);
                    await mermaid.run({nodes:[diagram]});
                }""",
                block,
            )
            svg = page.locator("svg").first
            expect(svg).to_be_visible()
            expect(svg).not_to_contain_text("Syntax error")
            if path == "README.md" and index == 0:
                for label in ["FastAPI", "PostgreSQL", "Hybrid search", "Background worker"]:
                    expect(svg).to_contain_text(label)
                for width in (390, 1080):
                    page.set_viewport_size({"width": width, "height": 850})
                    assert page.evaluate("document.body.scrollWidth <= innerWidth")
        print(f"Rendered diagrams in {path} ({len(blocks)})")


def playlist(page: Page) -> None:
    gallery = Path("docs/demos/index.html").resolve()
    page.goto(gallery.as_uri())
    player = page.locator("video")
    clips = sorted(gallery.parent.glob("*.mp4"))
    expect(page.locator("nav a")).to_have_count(len(clips))
    for clip in clips:
        link = page.locator(f'nav a[href="{clip.name}"]')
        link.click()
        expect(link).to_have_attribute("aria-current", "true")
        expect(player).to_have_js_property("src", clip.as_uri())
    print(f"Verified {len(clips)} offline playlist selections")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        diagrams(browser.new_page())
        playlist(browser.new_page())
        browser.close()
