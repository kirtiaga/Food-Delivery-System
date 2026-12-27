import shutil
import subprocess
from pathlib import Path

import dotenv
import pytest

import backend.app
from backend import scheduler

ROOT = Path(__file__).resolve().parents[2]


def test_scheduler_stops_when_required_database_does_not_match(app, monkeypatch, caplog):
    monkeypatch.setattr(dotenv, "load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.setattr(backend.app, "create_app", lambda: app)
    calls = []
    monkeypatch.setattr(scheduler, "run_tasks", lambda *args, **kwargs: calls.append(True))
    assert scheduler.main(["--once", "--require-database", "FoodDelivery_Test"]) == 1
    assert calls == []
    assert "does not match" in caplog.text


@pytest.mark.parametrize("name", ["install-scheduler.ps1", "run-scheduler.ps1"])
def test_windows_scheduler_scripts_have_valid_syntax(name):
    shell = shutil.which("powershell") or shutil.which("pwsh")
    if shell is None:
        pytest.skip("PowerShell is not installed.")
    path = str(ROOT / "deploy" / "windows" / name).replace("'", "''")
    command = (
        "$tokens = $null; $errors = $null; "
        "[System.Management.Automation.Language.Parser]::ParseFile("
        f"'{path}', [ref]$tokens, [ref]$errors) | Out-Null; "
        "if ($errors.Count) { $errors | ForEach-Object { $_.Message }; exit 1 }"
    )
    result = subprocess.run(
        [shell, "-NoProfile", "-NonInteractive", "-Command", command],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_linux_scheduler_service_runs_and_restarts_worker():
    service = (ROOT / "deploy" / "linux" / "food-delivery-scheduler.service").read_text(
        encoding="utf-8"
    )
    assert "-m backend.scheduler" in service
    assert "Restart=on-failure" in service
