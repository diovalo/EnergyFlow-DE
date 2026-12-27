"""Build the coverage report from validated local partitions."""

import json

from energyflow.extract import RAW, ROOT
from energyflow.validate import COUNTS


def main():
    report = json.loads((RAW / "manifest.json").read_bytes())
    totals = {key: [0, 0, 0] for key in [*COUNTS, "weather"]}
    details = []
    for filename, partition in report.items():
        name = filename.split("-")[0]
        rows = totals[name if name in COUNTS else "weather"]
        rows[0] += 1
        rows[1] += partition["rows"]
        rows[2] += sum(partition["missing"].values())
        for col, count in partition["missing"].items():
            details.append(f"| {filename} | {col.split(' [')[0]} | {count:,} |")
    lines = [
        "# Extraction coverage, 2020–2025",
        "",
        "All validated partitions have unique, consecutive delivery intervals within their own series. Missing cells count unavailable measurements across columns, so one interval can contribute several missing cells.",
        "",
        "| Dataset | Files | Rows | Missing cells |",
        "|---|---:|---:|---:|",
        *[
            f"| {key} | {files} | {rows:,} | {missing:,} |"
            for key, (files, rows, missing) in totals.items()
        ],
        "",
        "Price rows follow the delivery product duration. Weather rows count each location separately. See [data conventions](../DATA_SOURCES.md).",
        "",
        "## Missing source measurements",
        "",
        "| File | Series | Missing cells |",
        "|---|---|---:|",
        *details,
        "",
    ]
    (ROOT / "docs" / "coverage.md").write_text("\n".join(lines), encoding="utf8")


if __name__ == "__main__":
    main()
