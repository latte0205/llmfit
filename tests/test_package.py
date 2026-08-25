from pathlib import Path


def test_package_metadata_explicitly_includes_web_assets():
    metadata = (Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    assert 'llmfit/web_static/*.html' in metadata
    assert 'llmfit/web_static/*.css' in metadata
    assert 'llmfit/web_static/*.js' in metadata
