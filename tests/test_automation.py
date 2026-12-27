import importlib
from pathlib import Path

import pytest


@pytest.fixture
def runner(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    module = importlib.import_module("refresh_reports")
    monkeypatch.setattr(module, "LOGS", tmp_path)
    return module


def test_failed_quality_stops_reporting(runner, monkeypatch):
    monkeypatch.setattr(runner.analytics, "run", lambda: None)
    monkeypatch.setattr(runner.quality, "run", lambda: "fail")
    monkeypatch.setattr(
        runner, "connect", lambda: pytest.fail("Unexpected report refresh")
    )
    log = {"job": "test", "events": []}
    assert runner.refresh(2025, log) == 2
    assert log["stage"] == "quality"


def test_replacement_rollback(runner, tmp_path, monkeypatch):
    files = []
    for i in range(3):
        src = tmp_path / f"next{i}"
        dst = tmp_path / f"current{i}"
        src.write_text("updated")
        if i != 1:
            dst.write_text("previous")
        files.append((src, dst))
    replace = Path.replace

    def locked(src, dst):
        if src == files[2][0]:
            raise PermissionError
        return replace(src, dst)

    monkeypatch.setattr(Path, "replace", locked)
    with pytest.raises(PermissionError):
        runner.publish(files, tmp_path)
    assert files[0][1].read_text() == "previous"
    assert not files[1][1].exists()
    assert files[2][1].read_text() == "previous"


def test_job_error_redaction(runner, monkeypatch, capsys, tmp_path):
    pytest.importorskip("msvcrt")

    def fail(year, log):
        raise RuntimeError("private connection details")

    monkeypatch.setattr(runner, "refresh", fail)
    assert runner.main(2025) == 1
    assert "private" not in capsys.readouterr().out
    assert "private" not in next(tmp_path.glob("*.json")).read_text()
