import subprocess
import sys

import pytest

from kaggle_template.kaggle import OUTPUT_LIMIT, competition_intake, competition_slug, run_kaggle


@pytest.mark.parametrize(
    "value", ["--help", "https://kaggle.com.example.org/competitions/titanic", "../titanic"]
)
def test_competition_input_rejects_options_and_unrelated_urls(value):
    with pytest.raises(ValueError):
        competition_slug(value)


def test_intake_uses_locked_python_and_preserves_page_token(monkeypatch):
    def completed(command, **options):
        assert command == [
            sys.executable,
            "-m",
            "kaggle",
            "competitions",
            "files",
            "titanic",
            "--csv",
            "--page-size=15",
            "--page-token=page-1",
        ]
        assert options["stdin"] == subprocess.DEVNULL
        return subprocess.CompletedProcess(
            command, 0, "Next Page Token = page-2\ntest-secret-123\n" + "a" * OUTPUT_LIMIT, ""
        )

    monkeypatch.setenv("KAGGLE_API_TOKEN", "test-secret-123")
    monkeypatch.setattr(subprocess, "run", completed)
    intake = competition_intake(
        "https://www.kaggle.com/competitions/titanic/data", page_token="page-1"
    )
    assert intake.competition == "titanic"
    assert intake.links["rules"].endswith("/titanic/rules")
    assert intake.files.next_page_token == "page-2"
    assert intake.files.truncated
    assert len(intake.files.output) == OUTPUT_LIMIT
    assert "test-secret-123" not in intake.files.output
    assert "Next Page Token" not in intake.files.output


def test_cli_failure_reports_error_without_success_payload(monkeypatch):
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda command, **options: subprocess.CompletedProcess(command, 1, "", "403 Forbidden"),
    )
    result = run_kaggle(["competitions", "files", "titanic"], "https://www.kaggle.com")
    assert result.status == "cli_error"
    assert result.error == "403 Forbidden"
    assert result.output == ""
