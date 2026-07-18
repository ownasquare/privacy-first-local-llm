# Private Workbench Product Home Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the accepted local LLM stack into an approachable Private Workbench with a calm, task-oriented welcome page, quieter Open WebUI defaults, a friendly managed model label, and one-command browser entry while preserving every Phase 1 privacy and offline invariant.

**Architecture:** Serve a repo-owned static companion page from Open WebUI's existing same-origin `/static` mount through a read-only volume. Keep Open WebUI as the only authentication, chat, upload, retrieval, and citation authority; keep Chroma as the only vector store and the existing relay as the only cached-offline ingress. The page may fetch only same-origin `/health`, which is labeled as interface availability rather than model, RAG, or network readiness.

**Tech Stack:** Open WebUI v0.10.2, Ollama 0.32.1, Chroma 1.5.9, Docker Compose, semantic HTML, local CSS and vanilla JavaScript, Python 3.11+, argparse, pytest, Ruff, the existing privacy auditor, and the Codex in-app browser for Playwright-backed rendered proof.

---

## File Structure

Created files:

- `ui/workbench/index.html` — public-safe semantic welcome page and local navigation.
- `ui/workbench/styles.css` — warm editorial light/dark design, responsive layout, focus and reduced-motion rules.
- `ui/workbench/app.js` — bounded same-origin interface health state; it never reads or renders a response body.
- `ui/workbench/mark.svg` — local abstract workbench mark with no external references.
- `tests/contract/test_workbench_ui_contract.py` — asset, CSP, copy, navigation, accessibility, responsiveness, and no-remote-resource contracts.
- `docs/local-llm/decisions/0005-companion-product-home.md` — architecture/licensing decision record.
- `docs/local-llm/2026-07-18-phase-2-product-home.md` — required completion record with separated proof layers.

Modified files:

- `compose.yaml` — read-only static mount, task-oriented defaults, and fail-closed decluttering flags.
- `src/local_llm_ops/cli.py` — exact loopback workbench URL and `open` command.
- `src/local_llm_ops/privacy.py` — newly disabled sensitive capabilities become required policy.
- `src/local_llm_ops/webui.py` — human-facing `Workspace` name and description for the one managed local model row.
- `Makefile` — `make open`, existing source/runtime lifecycle unchanged.
- `tests/unit/test_cli.py` — exact URL, browser success/failure, and redacted output tests.
- `tests/unit/test_privacy.py` — expanded fail-closed flag set and fixtures.
- `tests/unit/test_webui.py` — friendly-name payload/readback/idempotence expectations.
- `tests/contract/test_compose_contract.py` — mount, suggestions, locale, pinning, and declutter contracts.
- `tests/contract/test_project_contract.py` — required product-home and ADR/completion surfaces.
- `README.md`, `SECURITY.md`, `docs/local-llm/ARCHITECTURE.md`, `docs/local-llm/QUICKSTART.md`, `docs/local-llm/TESTING.md`, `docs/local-llm/PRIVACY-THREAT-MODEL.md` — operator and proof-boundary updates.
- `docs/handoffs/2026-07-17-codex-privacy-first-local-llm.handoff.mdc` — final same-package continuation refresh after acceptance.

Deliberately unchanged unless a failing proof demonstrates otherwise:

- `compose.offline.yaml`, `src/local_llm_ops/offline_gateway.py`, the Chroma schema, RAG ingestion behavior, ports, networks, image/model locks, and unrelated shared runtime resources.

### Task 1: Lock the Product-Home Contract

**Files:**

- Create: `tests/contract/test_workbench_ui_contract.py`
- Modify: `tests/contract/test_project_contract.py`
- Test: `tests/contract/test_workbench_ui_contract.py`

- [ ] **Step 1: Write the failing static-product tests**

Create `tests/contract/test_workbench_ui_contract.py` with exact requirements:

```python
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

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for name, value in attrs:
            if value is not None:
                self.attributes.append((tag, name, value))


def _text(name: str) -> str:
    return (UI / name).read_text(encoding="utf-8")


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
        "A quiet workspace for questions, documents, and drafts.",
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
    ):
        assert contract in css
    for prohibited in ("linear-gradient", "radial-gradient", "backdrop-filter"):
        assert prohibited not in css
```

Add these required paths to `test_required_project_surfaces_exist()` in
`tests/contract/test_project_contract.py`:

```python
"ui/workbench/index.html",
"ui/workbench/styles.css",
"ui/workbench/app.js",
"ui/workbench/mark.svg",
"docs/local-llm/decisions/0005-companion-product-home.md",
"docs/local-llm/2026-07-18-phase-2-product-home.md",
```

- [ ] **Step 2: Run the focused tests and confirm the missing-product failure**

Run: `uv run pytest -q tests/contract/test_workbench_ui_contract.py tests/contract/test_project_contract.py::test_required_project_surfaces_exist`

Expected: FAIL because `ui/workbench/` and the two Phase 2 documents do not exist.

### Task 2: Build the Private Workbench Welcome Page

**Files:**

- Create: `ui/workbench/index.html`
- Create: `ui/workbench/styles.css`
- Create: `ui/workbench/app.js`
- Create: `ui/workbench/mark.svg`
- Test: `tests/contract/test_workbench_ui_contract.py`

- [ ] **Step 1: Create the semantic page and local mark**

Create `ui/workbench/index.html` with a strict local CSP, skip link, masthead, utility navigation,
availability state, a concise hero, two primary workflows, three-step document guidance, truthful
privacy/cost boundary copy, and footer attribution. Use only these resource references:

```html
<link rel="stylesheet" href="styles.css">
<img src="mark.svg" alt="" width="38" height="38">
<script src="app.js" defer></script>
```

Use exact destinations:

```html
<a class="button button--primary" href="/">Open workspace</a>
<a class="button button--secondary" href="/workspace/knowledge">Work with documents</a>
```

Use this exact narrow status contract:

```html
<p class="availability" id="interface-state" data-state="checking" role="status" aria-live="polite">
  <span class="availability__dot" aria-hidden="true"></span>
  <span><strong>Interface availability</strong><span id="interface-state-label">Checking interface</span></span>
</p>
```

Create `ui/workbench/mark.svg` as a local 38-by-38 view box containing an accessible-hidden,
abstract two-level work surface made only from `path` and `rect` elements with `currentColor`.

- [ ] **Step 2: Create the restrained responsive visual system**

Create `ui/workbench/styles.css` with:

```css
:root {
  color-scheme: light dark;
  --paper: #f5f1e8;
  --paper-raised: #fffdf7;
  --ink: #1d2822;
  --muted: #5e6a63;
  --forest: #244d3b;
  --forest-strong: #18392b;
  --clay: #a35f43;
  --rule: #cbc7bc;
  --available: #2d6b4e;
  --unavailable: #9c4937;
  --checking: #7a6a43;
  --shadow: 0 1.1rem 3rem rgb(35 45 39 / 0.08);
  --radius: 0.65rem;
  font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  background: var(--paper);
  color: var(--ink);
}

@media (prefers-color-scheme: dark) {
  :root {
    --paper: #171c19;
    --paper-raised: #202723;
    --ink: #edf0e9;
    --muted: #afb9b1;
    --forest: #8db9a0;
    --forest-strong: #b5d6c4;
    --clay: #d18b6d;
    --rule: #3c4841;
    --available: #84c9a7;
    --unavailable: #e39a82;
    --checking: #d2b878;
    --shadow: 0 1.1rem 3rem rgb(0 0 0 / 0.2);
  }
}

*, *::before, *::after { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body { margin: 0; min-width: 20rem; min-height: 100vh; background: var(--paper); }
a { color: inherit; }
.skip-link { position: fixed; inset: 0 auto auto 0; transform: translateY(-150%); z-index: 10; }
.skip-link:focus { transform: translateY(0); }
:focus-visible { outline: 3px solid var(--clay); outline-offset: 4px; }
.shell { width: min(100% - 2rem, 75rem); margin-inline: auto; }
.masthead { display: flex; align-items: center; justify-content: space-between; min-height: 5rem; border-bottom: 1px solid var(--rule); }
.brand { display: inline-flex; align-items: center; gap: 0.7rem; font-weight: 750; text-decoration: none; }
.utility-nav { display: flex; align-items: center; gap: 1rem; }
.utility-nav a { min-height: 2.75rem; display: inline-flex; align-items: center; text-underline-offset: 0.3rem; }
.hero { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(18rem, 0.8fr); gap: clamp(2rem, 5vw, 5rem); padding-block: clamp(4rem, 10vw, 8rem); }
.eyebrow { color: var(--clay); font-weight: 750; letter-spacing: 0.08em; text-transform: uppercase; font-size: 0.78rem; }
h1 { max-width: 12ch; margin: 0.35rem 0 1.2rem; font-family: ui-serif, Georgia, serif; font-size: clamp(3rem, 8vw, 6.4rem); line-height: 0.93; letter-spacing: -0.055em; }
.lede { max-width: 38rem; color: var(--muted); font-size: clamp(1.12rem, 2.5vw, 1.45rem); line-height: 1.55; }
.actions { display: flex; flex-wrap: wrap; gap: 0.8rem; margin-top: 2rem; }
.button { min-height: 2.75rem; display: inline-flex; align-items: center; justify-content: center; padding: 0.75rem 1rem; border: 1px solid var(--forest); border-radius: var(--radius); font-weight: 740; text-decoration: none; }
.button--primary { color: var(--paper-raised); background: var(--forest-strong); }
.button--secondary { color: var(--forest-strong); background: transparent; }
.brief { align-self: end; padding: 1.5rem; border: 1px solid var(--rule); border-radius: var(--radius); background: var(--paper-raised); box-shadow: var(--shadow); }
.availability { display: grid; grid-template-columns: auto 1fr; gap: 0.7rem; align-items: start; margin: 0; }
.availability strong, .availability span span { display: block; }
.availability span span { margin-top: 0.18rem; color: var(--muted); }
.availability__dot { width: 0.72rem; height: 0.72rem; margin-top: 0.32rem; border-radius: 50%; background: var(--checking); }
.availability[data-state="available"] .availability__dot { background: var(--available); }
.availability[data-state="unavailable"] .availability__dot { background: var(--unavailable); }
.brief__note { margin: 1.3rem 0 0; padding-top: 1.3rem; border-top: 1px solid var(--rule); color: var(--muted); line-height: 1.55; }
.section { padding-block: clamp(3.5rem, 8vw, 6rem); border-top: 1px solid var(--rule); }
.section__heading { display: grid; grid-template-columns: minmax(12rem, 0.45fr) 1fr; gap: 2rem; margin-bottom: 2.2rem; }
.section h2 { margin: 0; font-family: ui-serif, Georgia, serif; font-size: clamp(2rem, 5vw, 3.5rem); letter-spacing: -0.035em; }
.section__heading p { max-width: 43rem; margin: 0; color: var(--muted); line-height: 1.65; }
.steps { list-style: none; margin: 0; padding: 0; counter-reset: step; }
.steps li { counter-increment: step; display: grid; grid-template-columns: 3.5rem 1fr; gap: 1rem; padding: 1.45rem 0; border-top: 1px solid var(--rule); }
.steps li::before { content: "0" counter(step); color: var(--clay); font: 700 0.86rem ui-monospace, monospace; }
.steps h3 { margin: 0 0 0.35rem; font-size: 1.05rem; }
.steps p { margin: 0; color: var(--muted); line-height: 1.55; }
.principles { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1px; background: var(--rule); border: 1px solid var(--rule); }
.principles article { padding: 1.5rem; background: var(--paper-raised); }
.principles h3 { margin: 0 0 0.55rem; }
.principles p { margin: 0; color: var(--muted); line-height: 1.55; }
.footer { display: flex; justify-content: space-between; gap: 1rem; padding-block: 2rem; border-top: 1px solid var(--rule); color: var(--muted); font-size: 0.9rem; }

@media (max-width: 48rem) {
  .utility-nav a:not(:last-child) { display: none; }
  .hero, .section__heading { grid-template-columns: 1fr; }
  .hero { padding-block: 3.2rem; }
  .brief { align-self: auto; }
  .principles { grid-template-columns: 1fr; }
  .footer { flex-direction: column; }
}

@media (prefers-reduced-motion: reduce) {
  html { scroll-behavior: auto; }
  *, *::before, *::after { animation-duration: 0.01ms !important; animation-iteration-count: 1 !important; transition-duration: 0.01ms !important; }
}
```

The final file may add layout detail, hover/active states, and safer typography fallbacks, but may
not add remote resources, gradients, glass effects, glow, decorative AI imagery, or smaller targets.

- [ ] **Step 3: Add bounded interface-state JavaScript**

Create `ui/workbench/app.js`:

```javascript
(() => {
  'use strict';

  const state = document.querySelector('#interface-state');
  const label = document.querySelector('#interface-state-label');
  if (!state || !label) return;

  const setState = (value, message) => {
    state.dataset.state = value;
    label.textContent = message;
  };

  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 3500);

  fetch('/health', {
    cache: 'no-store',
    credentials: 'same-origin',
    redirect: 'error',
    signal: controller.signal,
  })
    .then((response) => {
      setState(response.ok ? 'available' : 'unavailable', response.ok ? 'Interface available' : 'Interface unavailable');
    })
    .catch(() => setState('unavailable', 'Interface unavailable'))
    .finally(() => window.clearTimeout(timeout));
})();
```

- [ ] **Step 4: Run the product-home contract**

Run: `uv run pytest -q tests/contract/test_workbench_ui_contract.py`

Expected: PASS.

### Task 3: Mount the Product Home and Declutter Open WebUI

**Files:**

- Modify: `compose.yaml:121-190`
- Modify: `tests/contract/test_compose_contract.py`
- Test: `tests/contract/test_compose_contract.py`

- [ ] **Step 1: Write the failing Compose expectations**

Add tests that assert:

```python
def test_open_webui_mounts_the_product_home_read_only() -> None:
    service = load_yaml("compose.yaml")["services"]["open-webui"]
    assert service["volumes"] == [
        "./data/open-webui:/app/backend/data",
        "./ui/workbench:/app/backend/open_webui/static/workbench:ro",
    ]


def test_open_webui_defaults_are_task_oriented_and_quiet() -> None:
    env = load_yaml("compose.yaml")["services"]["open-webui"]["environment"]
    assert env["WEBUI_NAME"] == "Private Workbench"
    assert env["DEFAULT_PINNED_MODELS"] == "${CHAT_MODEL:-qwen3:4b-instruct-2507-q4_K_M}"
    assert env["DEFAULT_LOCALE"] == "en"
    suggestions = json.loads(env["DEFAULT_PROMPT_SUGGESTIONS"])
    assert [item["title"] for item in suggestions] == [
        ["Review", "a document"],
        ["Compare", "sources"],
        ["Turn notes", "into a plan"],
        ["Improve", "a draft"],
    ]
    assert all(set(item) == {"title", "content"} for item in suggestions)
    for key in (
        "ENABLE_ADMIN_ANALYTICS",
        "ENABLE_AUTOMATIONS",
        "ENABLE_CALENDAR",
        "ENABLE_CHANNELS",
        "ENABLE_CODE_EXECUTION",
        "ENABLE_CODE_INTERPRETER",
        "ENABLE_EASTER_EGGS",
        "ENABLE_MEMORIES",
        "ENABLE_MEMORY_SYSTEM_CONTEXT",
        "ENABLE_MESSAGE_RATING",
        "ENABLE_NOTES",
        "ENABLE_USER_STATUS",
    ):
        assert env[key] == "False"
```

Import `json` at the top of `tests/contract/test_compose_contract.py`.

- [ ] **Step 2: Run the two tests and verify configuration drift is caught**

Run: `uv run pytest -q tests/contract/test_compose_contract.py::test_open_webui_mounts_the_product_home_read_only tests/contract/test_compose_contract.py::test_open_webui_defaults_are_task_oriented_and_quiet`

Expected: FAIL because the mount and defaults are absent.

- [ ] **Step 3: Add exact Open WebUI environment and mount values**

In `compose.yaml`, change `WEBUI_NAME` to `Private Workbench` and add:

```yaml
DEFAULT_PINNED_MODELS: ${CHAT_MODEL:-qwen3:4b-instruct-2507-q4_K_M}
DEFAULT_LOCALE: en
DEFAULT_PROMPT_SUGGESTIONS: >-
  [{"title":["Review","a document"],"content":"Review the attached document. Summarize its purpose, key points, open questions, and any claims that need verification."},{"title":["Compare","sources"],"content":"Compare the attached sources. Separate agreements, disagreements, and missing evidence, and cite the source for each important point."},{"title":["Turn notes","into a plan"],"content":"Turn these notes into a practical plan with outcomes, ordered actions, owners where stated, risks, and a clear first step."},{"title":["Improve","a draft"],"content":"Improve this draft for clarity and structure without changing its meaning. Flag any sentence whose intent is ambiguous."}]
ENABLE_ADMIN_ANALYTICS: "False"
ENABLE_AUTOMATIONS: "False"
ENABLE_CALENDAR: "False"
ENABLE_CHANNELS: "False"
ENABLE_CODE_EXECUTION: "False"
ENABLE_CODE_INTERPRETER: "False"
ENABLE_EASTER_EGGS: "False"
ENABLE_MEMORIES: "False"
ENABLE_MEMORY_SYSTEM_CONTEXT: "False"
ENABLE_MESSAGE_RATING: "False"
ENABLE_NOTES: "False"
ENABLE_USER_STATUS: "False"
```

Keep file upload, file context, citations, login, Ollama, and Chroma enabled. Add this volume after
the data volume:

```yaml
- ./ui/workbench:/app/backend/open_webui/static/workbench:ro
```

- [ ] **Step 4: Run the focused Compose contract**

Run: `uv run pytest -q tests/contract/test_compose_contract.py`

Expected: PASS.

### Task 4: Expand the Fail-Closed Privacy Audit

**Files:**

- Modify: `src/local_llm_ops/privacy.py:22-47`
- Modify: `tests/unit/test_privacy.py:17-95`
- Test: `tests/unit/test_privacy.py`

- [ ] **Step 1: Expand the expected disabled set and clean fixture**

Add these keys to `EXPECTED_FALSE_FLAGS` and set each to `"False"` in `clean_compose()`:

```python
"ENABLE_ADMIN_ANALYTICS",
"ENABLE_AUTOMATIONS",
"ENABLE_CALENDAR",
"ENABLE_CHANNELS",
"ENABLE_CODE_EXECUTION",
"ENABLE_CODE_INTERPRETER",
"ENABLE_EASTER_EGGS",
"ENABLE_MEMORIES",
"ENABLE_MEMORY_SYSTEM_CONTEXT",
"ENABLE_MESSAGE_RATING",
"ENABLE_NOTES",
"ENABLE_USER_STATUS",
```

- [ ] **Step 2: Run the complete-set policy test and confirm failure**

Run: `uv run pytest -q tests/unit/test_privacy.py::test_open_webui_fail_closed_policy_covers_the_complete_compose_set`

Expected: FAIL because `WEBUI_FALSE_POLICY` does not yet cover the new keys.

- [ ] **Step 3: Add exact privacy findings**

Append these entries to `WEBUI_FALSE_POLICY`:

```python
("ENABLE_ADMIN_ANALYTICS", "admin-analytics-enabled"),
("ENABLE_AUTOMATIONS", "automations-enabled"),
("ENABLE_CALENDAR", "calendar-enabled"),
("ENABLE_CHANNELS", "channels-enabled"),
("ENABLE_CODE_EXECUTION", "code-execution-enabled"),
("ENABLE_CODE_INTERPRETER", "code-interpreter-enabled"),
("ENABLE_EASTER_EGGS", "easter-eggs-enabled"),
("ENABLE_MEMORIES", "memories-enabled"),
("ENABLE_MEMORY_SYSTEM_CONTEXT", "memory-context-enabled"),
("ENABLE_MESSAGE_RATING", "message-rating-enabled"),
("ENABLE_NOTES", "notes-enabled"),
("ENABLE_USER_STATUS", "user-status-enabled"),
```

- [ ] **Step 4: Run the privacy unit suite**

Run: `uv run pytest -q tests/unit/test_privacy.py`

Expected: PASS, including parametrized rejection of every unsafe flag.

### Task 5: Give the Managed Model a Human Label

**Files:**

- Modify: `src/local_llm_ops/webui.py:19-33,447-487,699-767`
- Modify: `tests/unit/test_webui.py`
- Test: `tests/unit/test_webui.py`

- [ ] **Step 1: Change representative model tests to require friendly metadata**

Use these exact managed values in create, update, existing, and readback fixtures:

```python
"name": "Workspace",
"meta": {
    "description": "Write, review, compare, and work with your local documents.",
    "managed_by": "privacy-first-local-llm",
    "capabilities": EXPECTED_CAPABILITIES,
},
```

Keep model `id` and `base_model_id` unchanged. Keep the test that rejects unmanaged renamed native
records; only a record carrying this project's `managed_by` marker may use the friendly label.

- [ ] **Step 2: Run WebUI tests and confirm the old technical label fails**

Run: `uv run pytest -q tests/unit/test_webui.py`

Expected: FAIL on managed payload/name/readback expectations.

- [ ] **Step 3: Add managed presentation constants and enforce readback**

Add:

```python
MANAGED_MODEL_NAME = "Workspace"
MANAGED_MODEL_DESCRIPTION = "Write, review, compare, and work with your local documents."
```

In `_managed_payload`, set `meta["description"] = MANAGED_MODEL_DESCRIPTION` and return
`"name": MANAGED_MODEL_NAME`. In `_create_model`, use the same name and description. In
`_confirm_managed_record` and the idempotent branch of `_reconcile_model`, require:

```python
record.name == MANAGED_MODEL_NAME
record.meta.get("description") == MANAGED_MODEL_DESCRIPTION
```

Do not weaken owner, native row, empty grants, active state, exact capabilities, non-thinking,
token limit, stale-row retirement, catalog, proxy, redirect, or response-size checks.

- [ ] **Step 4: Run the WebUI provisioning suite**

Run: `uv run pytest -q tests/unit/test_webui.py`

Expected: PASS.

### Task 6: Add One-Command Product Entry

**Files:**

- Modify: `src/local_llm_ops/cli.py:5-83,214-236,326-356`
- Modify: `Makefile:12-31,103-105`
- Modify: `tests/unit/test_cli.py`
- Test: `tests/unit/test_cli.py`

- [ ] **Step 1: Write exact URL and browser behavior tests**

Add:

```python
def test_open_uses_exact_loopback_product_home_without_exposing_config(
    tmp_path: Path, capsys: object, monkeypatch: object
) -> None:
    write_example(tmp_path)
    (tmp_path / ".env").write_text(
        "BIND_ADDRESS=127.0.0.1\nWEBUI_PORT=4311\nPRIVATE_MARKER=do-not-print\n",
        encoding="utf-8",
    )
    opened: list[str] = []
    monkeypatch.setattr(cli.webbrowser, "open", lambda url, new=0: opened.append(url) or True)

    assert main(["--root", str(tmp_path), "open"]) == 0
    assert opened == ["http://127.0.0.1:4311/static/workbench/index.html"]
    output = capsys.readouterr().out
    assert "Private Workbench opened." in output
    assert "do-not-print" not in output


def test_open_reports_a_safe_manual_url_when_browser_launch_fails(
    tmp_path: Path, capsys: object, monkeypatch: object
) -> None:
    write_example(tmp_path)
    monkeypatch.setattr(cli.webbrowser, "open", lambda url, new=0: False)

    assert main(["--root", str(tmp_path), "open"]) == 1
    output = capsys.readouterr().err
    assert "http://127.0.0.1:3000/static/workbench/index.html" in output
```

- [ ] **Step 2: Run both tests and verify the command is missing**

Run: `uv run pytest -q tests/unit/test_cli.py -k 'open_'`

Expected: FAIL because argparse does not know `open`.

- [ ] **Step 3: Implement exact loopback opening**

Import `webbrowser`, add an `open` subparser, and add:

```python
WORKBENCH_PATH = "/static/workbench/index.html"


def _workbench_url(root: Path) -> str:
    values = load_project_values(root)
    bind_address = get_text(values, "BIND_ADDRESS", default="127.0.0.1")
    if bind_address != "127.0.0.1":
        raise ConfigError("Workbench opening requires the supported IPv4 loopback bind")
    port = get_int(values, "WEBUI_PORT", default=3000, minimum=1, maximum=65535)
    return f"http://127.0.0.1:{port}{WORKBENCH_PATH}"


def _open_workbench(root: Path) -> int:
    url = _workbench_url(root)
    if webbrowser.open(url, new=2):
        print("Private Workbench opened.")
        return 0
    print(f"Browser launch was unavailable. Open {url}", file=sys.stderr)
    return 1
```

Route `options.command == "open"` to `_open_workbench(root)`. Do not start, stop, or select a
runtime mode inside this command.

- [ ] **Step 4: Add the Make target**

Add `open` to `.PHONY` and:

```make
open: health ## Check the interface, then open the Private Workbench home.
	$(CLI) open
```

The `health` dependency is the readiness gate. The CLI still provides a usable direct command for
operators who intentionally need only URL opening.

- [ ] **Step 5: Run CLI and Makefile contracts**

Run: `uv run pytest -q tests/unit/test_cli.py tests/contract/test_project_contract.py`

Expected: PASS.

### Task 7: Document the Product and Its Boundaries

**Files:**

- Create: `docs/local-llm/decisions/0005-companion-product-home.md`
- Create: `docs/local-llm/2026-07-18-phase-2-product-home.md`
- Modify: `README.md`
- Modify: `SECURITY.md`
- Modify: `docs/local-llm/ARCHITECTURE.md`
- Modify: `docs/local-llm/QUICKSTART.md`
- Modify: `docs/local-llm/TESTING.md`
- Modify: `docs/local-llm/PRIVACY-THREAT-MODEL.md`
- Test: `tests/contract/test_project_contract.py`

- [ ] **Step 1: Write ADR 0005**

Record status `Accepted`, context, decision, and consequences. State that the same-origin static
page adds no backend/API/storage/auth boundary; Open WebUI remains the only chat/RAG authority;
`CUSTOM_NAME`, custom-CSS DOM surgery, iframe wrapping, and an Open WebUI fork were rejected; the
route and mount are pinned-version integration points covered by tests; attribution is preserved.

- [ ] **Step 2: Update operator-facing manuals**

Add the product-home route and `make open` to README and Quickstart. Update Architecture with the
browser route map. Update Security and the threat model with its unauthenticated public-safe static
nature, strict same-origin asset/health behavior, and the narrow `/health` claim. Update Testing
with source, responsive/light-dark browser, navigation, network, and cached-offline acceptance.

- [ ] **Step 3: Create the Phase 2 completion record skeleton**

Create `docs/local-llm/2026-07-18-phase-2-product-home.md` with sections for intent, files, UI
states, privacy/cost boundaries, source-level proof, live runtime proof, browser/citation proof,
offline network proof, unclaimed proof, and final commit. Mark proof sections `Pending` until their
commands and observed results actually run; replace every pending status before final completion.

- [ ] **Step 4: Run documentation contracts**

Run: `uv run pytest -q tests/contract/test_project_contract.py`

Expected: PASS with all local links resolving and completion proof-boundary labels present.

### Task 8: Run Source and Packaging Acceptance

**Files:**

- Verify: all changed source, test, UI, Compose, and documentation paths

- [ ] **Step 1: Run focused suites**

Run: `uv run pytest -q tests/contract/test_workbench_ui_contract.py tests/contract/test_compose_contract.py tests/unit/test_privacy.py tests/unit/test_webui.py tests/unit/test_cli.py`

Expected: PASS.

- [ ] **Step 2: Run the complete source gate**

Run: `make check`

Expected: Ruff lint/format, full pytest, and strict privacy audit PASS.

- [ ] **Step 3: Build distributable packages**

Run: `uv build`

Expected: source distribution and wheel build successfully.

- [ ] **Step 4: Resolve every supported Compose variant**

Run base, native-host, cached-offline, NVIDIA, and AMD `docker compose config --quiet` combinations
using the existing exact files/profiles.

Expected: every configuration exits 0; no service or port is added.

- [ ] **Step 5: Check patch hygiene**

Run: `git diff --check`

Expected: no whitespace errors.

### Task 9: Prove the Running Product

**Files:**

- Verify: `compose.yaml`, `ui/workbench/`, live project containers, ignored screenshots under `artifacts/`

- [ ] **Step 1: Recreate the accepted cached-offline stack**

Run: `make up-offline`

Expected: only this project's Ollama, Chroma, Open WebUI, and loopback relay are healthy; model
provisioning updates the managed row to `Workspace`; unrelated containers/listeners remain intact.

- [ ] **Step 2: Run local runtime proof**

Run: `make status-offline`, `make health`, and `make verify-offline`.

Expected: four services healthy, loopback endpoints healthy, current cached verifier identity
accepted, component checks pass, and both app/relay direct-IP egress probes fail as designed.

- [ ] **Step 3: Validate the product home in the in-app browser**

Reuse the existing authenticated browser tab and navigate to
`http://127.0.0.1:3000/static/workbench/index.html`. Verify DOM, zero console warnings/errors,
availability state, primary and document navigation, tab order, visible focus, 200% zoom behavior,
390/768/1440 widths, light/dark media emulation, and reduced motion. Inspect screenshots rather
than treating their existence as proof.

Expected: calm non-AI visual language, no overflow or clipped copy, 44-pixel controls, correct
light/dark contrast, no gradients/glass/glow/robot/sparkle motifs, and no non-loopback request.

- [ ] **Step 4: Validate the quieter Open WebUI surface**

Navigate to `/`. Confirm `Workspace` is the human model label, the four task-oriented starters are
present, Notes and novelty/automation/code surfaces are absent, document upload remains available,
and Open WebUI attribution remains visible.

Expected: everyday controls are task-oriented and the technical model ID remains available only
in administrative/diagnostic detail.

- [ ] **Step 5: Repeat one synthetic RAG citation check**

Use Open WebUI's real Add-text knowledge path with the existing synthetic marker fixture. In a
fresh chat, retrieve the marker with a visible local citation, then delete the synthetic knowledge
and prove fresh-chat non-retrieval. Do not claim direct file-picker proof.

Expected: citation behavior remains green after permission/default changes; cleanup is visible.

### Task 10: Close Out, Audit, and Commit

**Files:**

- Modify: `docs/local-llm/2026-07-18-phase-2-product-home.md`
- Modify: `docs/handoffs/2026-07-17-codex-privacy-first-local-llm.handoff.mdc`
- Verify: exact intentional Git path set

- [ ] **Step 1: Replace completion-record pending states with observed evidence**

Record exact test counts, source/live/browser/offline-network results, screenshot paths, runtime
scope, citation cleanup, and unclaimed picker/restore/performance/host-wide proof. Do not flatten
the evidence layers.

- [ ] **Step 2: Run an independent settled-tree review**

Ask a fresh reviewer to inspect only the final diff for P0-P2 security, privacy, accessibility,
license, runtime, and regression defects. Fix any actionable finding and rerun the affected layer.

- [ ] **Step 3: Refresh the durable 12-section handoff and full next-item inventory**

Update the existing same project handoff with Phase 2 architecture, decisions, exact validation,
browser evidence, risks, preservation rules, and prioritized next items. Keep or refresh its global
handoff link as required by the home post-chat rule.

- [ ] **Step 4: Release automation-owned resources**

Run the home one-shot memory release command with reason `closeout`. Finalize automation-owned
browser tabs as the last browser action, keeping only the useful product-home deliverable if a tab
is intentionally left visible.

- [ ] **Step 5: Rerun the final settled-tree gates**

Run: `make check`, `uv build`, every supported Compose `config --quiet`, `git diff --check`,
`make status-offline`, `make health`, and `make verify-offline`.

Expected: all selected source, package, configuration, runtime, and cached-offline gates PASS.

- [ ] **Step 6: Commit exact validated paths**

Stage only the Phase 2 implementation, tests, UI, documentation, plan, and handoff paths. Commit
with message:

```text
Productize the private local LLM workbench
```

Expected: clean `dev` branch after commit. No remote exists, so no push or hosted-deployment claim
is made.
