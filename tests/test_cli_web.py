from click.testing import CliRunner

from llmfit.cli import main


def test_web_help_and_host_validation():
    runner = CliRunner()
    assert runner.invoke(main, ["web", "--help"]).exit_code == 0
    result = runner.invoke(main, ["web", "--host", "0.0.0.0"])
    assert result.exit_code != 0
    assert "loopback" in result.output.lower()


def test_web_delegates_to_server(monkeypatch):
    calls = []
    monkeypatch.setattr("llmfit.web.serve", lambda **kwargs: calls.append(kwargs))
    result = CliRunner().invoke(main, ["web", "--port", "8123", "--no-open"])
    assert result.exit_code == 0
    assert calls == [{"host": "127.0.0.1", "port": 8123, "open_browser": False}]
