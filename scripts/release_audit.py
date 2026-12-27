"""Read-only preflight for the source ZIP and the local Git file list."""

import re
import subprocess
from io import BytesIO
from pathlib import PurePosixPath
from zipfile import ZipFile

# Report the rule and file only. Never print a matched value.
PATTERNS = {
    "personal path": rb"(?i)(?:[a-z]:[\\/]+users[\\/]+|/(?:home|Users)/)[^/\\\s]+",
    "private key": rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----",
    "credential URL": rb"(?i)(?:https?|postgres(?:ql)?)://[^/\s:@]+:[^/\s@]+@",
    "access token": rb"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|AKIA[A-Z0-9]{16})\b",
    "literal secret": rb"""(?im)^\s*['"]?(?:\w+_)?(?:password|api_key|secret|access_token)['"]?[ \t]*[:=][ \t]*(?:['"][^'"\r\n$]{8,}['"]|[a-z0-9_+./=-]{12,}\s*$)""",
}


def check_content(name, content):
    if name.endswith(".xlsx"):
        with ZipFile(BytesIO(content)) as book:
            for part in book.namelist():
                if part.endswith((".xml", ".rels")):
                    check_content(name + "!" + part, book.read(part))
        return
    if name.endswith(".png"):
        return
    for rule, pattern in PATTERNS.items():
        if re.search(pattern, content):
            raise ValueError(f"{rule} in {name}")
    if name == ".env.example" and content.decode("ascii").splitlines() != [
        "POSTGRES_PASSWORD=",
        "ENERGYFLOW_PASSWORD=",
        "ENERGYFLOW_PORT=5432",
    ]:
        raise ValueError("Unexpected environment example")


def git_sources(root):
    raw = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=root,
    )
    return {
        path
        for path in raw.decode("utf-8").split("\0")
        if path and PurePosixPath(path).name != ".gitkeep"
    }


def audit(root, archive):
    names = archive.namelist()
    if not names or len({n.casefold() for n in names}) != len(names):
        raise ValueError("Empty archive or case-insensitive filename collision")
    for name in names:
        path = PurePosixPath(name)
        if (
            path.is_absolute()
            or ".." in path.parts
            or "\\" in name
            or ":" in name
            or name.startswith(("logs/", "data/", "dist/", "excel/outputs/"))
            or any(
                part in (".git", ".pbi", ".venv", "__pycache__") for part in path.parts
            )
            or (path.name.startswith(".env") and name != ".env.example")
        ):
            raise ValueError("Unexpected archive path")
        content = archive.read(name)
        if content != (root / name).read_bytes():
            raise ValueError(f"Source changed while packaging {name}")
        check_content(name, content)
    if (root / ".git").exists():
        candidates = git_sources(root)
        if candidates != set(names):
            raise ValueError(
                f"Git and ZIP differ: {len(candidates - set(names))} Git-only and "
                f"{len(set(names) - candidates)} ZIP-only files. Review the file lists."
            )
        print("Git and ZIP source lists agree (excluding directory placeholders).")
    print(f"Checked {len(names)} source files.")
