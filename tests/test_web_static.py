from pathlib import Path


ROOT = Path(__file__).parents[1] / "llmfit" / "web_static"


def test_static_assets_are_accessible_and_semantic():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    css = (ROOT / "styles.css").read_text(encoding="utf-8")
    assert '<label for="ram">' in html
    assert 'aria-live="polite"' in html
    assert 'id="local-dashboard" hidden' in html
    assert "Your values stay in this browser" in html
    assert "<script src=" in html and "<script>" not in html
    for token in ("--blue", "--green", "--yellow", "--red", ":focus-visible", "prefers-reduced-motion"):
        assert token in css


def test_public_javascript_has_no_device_or_ollama_target():
    js = (ROOT / "app.js").read_text(encoding="utf-8")
    lowered = js.lower()
    for forbidden in ("localhost", "127.0.0.1", "/api/tags", "/api/ps", "nvidia-smi", "navigator.hardwareconcurrency"):
        assert forbidden not in lowered
    assert 'fetch("/api/capabilities"' in js
    assert "0.72" in js and "0.60" in js and "Q4_K_M" in js
