"""Exercise release checks using temporary files and fabricated values."""

import importlib
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pytest


@pytest.fixture
def release(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    return importlib.import_module("release_audit")


def test_sensitive_values_redacted(release):
    sample = b"dummy" * 4
    for prefix in (b"ENERGYFLOW_PASSWORD=", b"ghp_", b"C:\\" + b"Users\\"):
        with pytest.raises(ValueError) as err:
            release.check_content("sample.txt", prefix + sample * 2)
        assert sample.decode() not in str(err.value)
    with pytest.raises(ValueError, match="environment example"):
        release.check_content(".env.example", b"POSTGRES_PASSWORD=abc")


def test_workbook_metadata_checked(release):
    buf = BytesIO()
    with ZipFile(buf, "w") as archive:
        archive.writestr(
            "docProps/core.xml", b"postgresql:" + b"//demo:example@localhost"
        )
    with pytest.raises(ValueError, match="credential URL"):
        release.check_content("template.xlsx", buf.getvalue())


def test_unexpected_files_block_delivery(release, tmp_path, monkeypatch):
    (tmp_path / ".git").mkdir()
    (tmp_path / "README.md").write_bytes(b"demo")
    monkeypatch.setattr(release, "git_sources", lambda root: {"README.md", "extra.txt"})
    with ZipFile(BytesIO(), "w") as archive:
        archive.writestr("README.md", b"demo")
        with pytest.raises(ValueError, match="Git and ZIP differ"):
            release.audit(tmp_path, archive)
    with ZipFile(BytesIO(), "w") as archive:
        archive.writestr("data/raw/file.csv", b"data")
        with pytest.raises(ValueError, match="archive path"):
            release.audit(tmp_path, archive)


def test_repeatable_build(release, tmp_path):
    package = importlib.import_module("package_source")
    (tmp_path / "README.md").write_text("demo", encoding="utf-8")
    a, b = tmp_path / "a.zip", tmp_path / "b.zip"
    package.write_bundle(a, tmp_path)
    (tmp_path / "README.md").touch()
    package.write_bundle(b, tmp_path)
    assert a.read_bytes() == b.read_bytes()
    with ZipFile(a) as archive:
        release.audit(tmp_path, archive)
