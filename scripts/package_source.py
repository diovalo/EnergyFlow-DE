"""Build the source distribution and run portable tests from its extracted tree."""

import hashlib
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from release_audit import audit

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = [
    ".github/workflows/ci.yml",
    ".gitignore",
    ".gitattributes",
    ".env.example",
    "pyproject.toml",
    "compose.yaml",
    "requirements-win-py313.txt",
    "README.md",
    "LICENSE",
    "SETUP.md",
    "assets/EnergyFlow-DE.html",
    "assets/readme-hero.png",
    "scripts/portfolio.html.in",
    "assets/screenshots/powerbi-[1-9].png",
    "DATA_SOURCES.md",
    "docs/*.md",
    "docs/hourly_checks.csv",
    "src/energyflow/*.py",
    "scripts/*.py",
    "scripts/CheckJdbc.java",
    "tests/*.py",
    "config/quality.toml",
    "database/**/*.sql",
    "analytics/sql/*.sql",
    "excel/template.xlsx",
    "excel/template.mjs",
    "excel/README.md",
    "power_automate/EnergyFlow.robin",
    "power_automate/README.md",
    "powerbi/EnergyFlow.pbip",
    "powerbi/*/.platform",
    "powerbi/*/definition.pbism",
    "powerbi/*/diagramLayout.json",
    "powerbi/*/definition.pbir",
    "powerbi/*/definition/**/*.json",
    "powerbi/*/definition/**/*.tmdl",
    "powerbi/*/StaticResources/**/*.json",
]


def sources(root):
    for path in sorted({p for pattern in PATTERNS for p in root.glob(pattern)}):
        if not path.is_file() or path.resolve() != path:
            raise ValueError(f"Unexpected source entry {path.name}")
        yield path.relative_to(root)


def write_bundle(bundle, root):
    with ZipFile(bundle, "w") as archive:
        for name in sorted(sources(root), key=lambda path: path.as_posix()):
            entry = ZipInfo(name.as_posix(), date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(
                entry, (root / name).read_bytes(), compress_type=ZIP_DEFLATED
            )


def main():
    out = ROOT / "dist"
    out.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=out) as tmp:
        bundle = Path(tmp) / "EnergyFlow-source.zip"
        clean = Path(tmp) / "checkout"
        write_bundle(bundle, ROOT)
        with ZipFile(bundle) as z:
            audit(ROOT, z)
            z.extractall(clean)
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("ENERGYFLOW_", "POSTGRES_"))
        }
        env["PYTHONPATH"] = str(clean / "src")
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                "-m",
                "not postgres and not historical",
            ],
            cwd=clean,
            env=env,
            check=True,
        )
        digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
        checksum = bundle.with_suffix(".zip.sha256")
        checksum.write_bytes(f"{digest}  {bundle.name}\n".encode("ascii"))
        bundle.replace(out / bundle.name)
        checksum.replace(out / checksum.name)
        print(f"Verified {bundle.name}")


if __name__ == "__main__":
    main()
