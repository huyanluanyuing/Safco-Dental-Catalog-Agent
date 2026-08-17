from typer.testing import CliRunner

from safco_agent.cli import app


runner = CliRunner()


def test_cli_help_lists_crawl_and_gemini_commands():
    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0
    assert "crawl" in result.stdout
    assert "healthcheck-gemini" in result.stdout
