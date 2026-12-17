"""Start Django in a new process, as a project that installs the package does."""

import os
import subprocess
import sys
from pathlib import Path

MANAGE = Path(__file__).parent / "project" / "manage.py"


def run_check(**env: str) -> subprocess.CompletedProcess[str]:
    inherited = {k: v for k, v in os.environ.items() if k != "DJANGO_SETTINGS_MODULE"}
    return subprocess.run(
        [sys.executable, str(MANAGE), "check", "--fail-level", "WARNING"],
        env=inherited | env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_check_reports_no_errors() -> None:
    result = run_check()

    assert result.returncode == 0, result.stderr
    assert "no issues" in result.stdout


def test_unknown_key_stops_django_and_is_named(tmp_path: Path) -> None:
    (tmp_path / "wrong_settings.py").write_text(
        'from settings import *\n\nLGPD = {"SMAL_AGENT": True}\n'
    )

    result = run_check(PYTHONPATH=str(tmp_path), DJANGO_SETTINGS_MODULE="wrong_settings")

    assert result.returncode != 0
    assert "ImproperlyConfigured: Unknown key in the LGPD setting: 'SMAL_AGENT'." in result.stderr


def test_unknown_subject_model_stops_django(tmp_path: Path) -> None:
    (tmp_path / "wrong_settings.py").write_text(
        'from settings import *\n\nLGPD = {"SUBJECT_MODEL": "school.Nobody"}\n'
    )

    result = run_check(PYTHONPATH=str(tmp_path), DJANGO_SETTINGS_MODULE="wrong_settings")

    assert result.returncode != 0
    assert "ImproperlyConfigured: LGPD['SUBJECT_MODEL']" in result.stderr
