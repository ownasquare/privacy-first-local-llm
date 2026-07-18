from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UI = ROOT / "ui" / "workbench"


class _DocumentParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.attributes: list[tuple[str, str, str]] = []
        self.elements: list[tuple[str, dict[str, str]]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: value for name, value in attrs if value is not None}
        self.elements.append((tag, values))
        for name, value in attrs:
            if value is not None:
                self.attributes.append((tag, name, value))


def _text(name: str) -> str:
    return (UI / name).read_text(encoding="utf-8")


def _relative_luminance(color: str) -> float:
    channels = [int(color[index : index + 2], 16) / 255 for index in (1, 3, 5)]
    linear = [
        channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
        for channel in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(first: str, second: str) -> float:
    light, dark = sorted((_relative_luminance(first), _relative_luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def test_workbench_assets_are_complete_and_local() -> None:
    assert {path.name for path in UI.iterdir() if path.is_file()} == {
        "app.js",
        "index.html",
        "mark.svg",
        "styles.css",
    }
    html = _text("index.html")
    parser = _DocumentParser()
    parser.feed(html)
    resource_values = [
        value
        for tag, name, value in parser.attributes
        if (tag, name) in {("link", "href"), ("script", "src"), ("img", "src")}
    ]
    assert resource_values == ["styles.css", "mark.svg", "app.js"]
    assert not re.search(r"(?:https?:)?//", "\n".join(resource_values), re.IGNORECASE)


def test_workbench_has_safe_copy_navigation_and_csp() -> None:
    html = _text("index.html")
    for phrase in (
        "Private Workbench",
        "What would you like to work on?",
        "Start a chat",
        "Open workspace",
        "Work with documents",
        "Add material",
        "Ask a focused question",
        "Review the source",
        "Interface availability",
    ):
        assert phrase in html
    assert 'href="/"' in html
    assert 'href="/workspace/knowledge"' in html
    assert 'href="#main"' in html
    assert 'http-equiv="Content-Security-Policy"' in html
    for directive in (
        "default-src 'self'",
        "connect-src 'self'",
        "frame-src 'none'",
        "object-src 'none'",
        "base-uri 'none'",
        "form-action 'none'",
    ):
        assert directive in html
    assert "fully private" not in html.lower()
    assert "completely offline" not in html.lower()
    assert "100% secure" not in html.lower()


def test_primary_actions_and_compact_help_have_accessible_structure() -> None:
    html = _text("index.html")
    primary_actions = re.search(
        r'<div class="task-grid"[^>]*data-primary-actions[^>]*>(.*?)</div>',
        html,
        re.DOTALL,
    )
    assert primary_actions is not None
    assert len(re.findall(r"<a\s", primary_actions.group(1))) == 2

    parser = _DocumentParser()
    parser.feed(html)
    info_buttons = [
        attributes
        for tag, attributes in parser.elements
        if tag == "button" and "info-button" in attributes.get("class", "").split()
    ]
    assert len(info_buttons) == 2
    described_by = [button.get("aria-describedby") for button in info_buttons]
    assert all(button.get("type") == "button" for button in info_buttons)
    assert all(button.get("aria-label") for button in info_buttons)
    assert all(button.get("aria-expanded") == "false" for button in info_buttons)
    assert None not in described_by
    assert len(set(described_by)) == len(described_by)

    tooltips = {
        attributes.get("id")
        for tag, attributes in parser.elements
        if tag == "span" and attributes.get("role") == "tooltip"
    }
    assert set(described_by) == tooltips
    assert "Keep local copies protected." in html


def test_health_script_is_bounded_and_never_renders_response_content() -> None:
    script = _text("app.js")
    assert "fetch('/health'" in script
    assert "cache: 'no-store'" in script
    assert "redirect: 'error'" in script
    assert "AbortController" in script
    assert "Interface available" in script
    assert "Interface unavailable" in script
    assert ".json(" not in script
    assert ".text(" not in script
    assert "innerHTML" not in script
    assert "aria-expanded" in script
    assert "event.key !== 'Escape'" in script
    assert "data-dismissed" in script
    assert not re.search(r"https?://", script, re.IGNORECASE)


def test_styles_cover_accessibility_responsiveness_and_both_color_schemes() -> None:
    css = _text("styles.css")
    for contract in (
        "color-scheme: light dark",
        "@media (prefers-color-scheme: dark)",
        "@media (prefers-reduced-motion: reduce)",
        "@media (max-width: 48rem)",
        ":focus-visible",
        "min-height: 2.75rem",
        ".info-button",
        'info[data-open="true"]',
        'info[data-dismissed="true"]',
    ):
        assert contract in css
    assert "min-width: 2.75rem" in css
    for prohibited in ("linear-gradient", "radial-gradient", "backdrop-filter"):
        assert prohibited not in css


def test_small_accent_text_meets_wcag_aa_contrast() -> None:
    css = _text("styles.css")
    paper = re.search(r"--paper:\s*(#[0-9a-f]{6});", css, re.IGNORECASE)
    clay = re.search(r"--clay:\s*(#[0-9a-f]{6});", css, re.IGNORECASE)
    assert paper is not None
    assert clay is not None
    assert _contrast(paper.group(1), clay.group(1)) >= 4.5


def test_external_mark_defines_visible_light_and_dark_colors() -> None:
    css = _text("styles.css")
    svg = _text("mark.svg")
    paper_colors = re.findall(r"--paper:\s*(#[0-9a-f]{6});", css, re.IGNORECASE)
    mark_colors = re.findall(r":root\s*{\s*color:\s*(#[0-9a-f]{6});", svg, re.IGNORECASE)
    assert len(paper_colors) == 2
    assert len(mark_colors) == 2
    assert "@media (prefers-color-scheme: dark)" in svg
    assert ".brand img" not in css
    assert _contrast(paper_colors[0], mark_colors[0]) >= 3
    assert _contrast(paper_colors[1], mark_colors[1]) >= 3
