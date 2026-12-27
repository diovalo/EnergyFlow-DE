# Phase 9 — Attended reporting refresh

The desktop flow runs the local reporting job for the existing 2020–2025 warehouse. It uses the project virtual environment, the local PostgreSQL connection and a separate desktop Excel instance. It requires a signed-in Windows desktop, Docker with the database running, and Phase 8 dependencies. Close the generated workbook and PDF before refreshing.

## Set up the flow once

1. In Power Automate Desktop, create a desktop flow called **EnergyFlow DE reporting** using the classic designer language (Power Fx off).
2. Open [EnergyFlow.robin](EnergyFlow.robin) in a text editor. Copy its entire contents and paste into the empty Main actions pane. Confirm that ProjectRoot points to D:\EnergyFlow-DE. The file is action text, not a solution ZIP.
3. Save and run the flow. The final message contains the quality status and warning count. For a different year edit the numeric year in the Run DOS command action. The script accepts only 2020–2025.
4. Open [EnergyFlow.pbip](../powerbi/EnergyFlow.pbip) and select **Home → Refresh** to load the new CSV snapshots in the default import mode.

The local validator checks syntax and action parameters without running the flow. From the project root, run either of these commands in PowerShell.

~~~powershell
pad-local.exe robin validate --file power_automate/EnergyFlow.robin
.\.venv\Scripts\python.exe scripts\refresh_reports.py --year 2025
~~~

## What the job changes

The job updates SQL analytics and runs the [quality checks](../docs/quality.md). It records a monitoring run even when a rule fails. It does not retrieve upstream data or reload warehouse facts. A pass or warning permits the job to stage seven Power BI import files, the Excel management workbook and a ten-page PDF. The warehouse lock protects the reporting snapshot from other project loaders. The Windows job lock excludes concurrent reporting jobs.

The job checks CSV schemas, hourly coverage, quality run ID, workbook integrity and PDF page count. Excel verifies dashboard values before and after reopening. The job replaces the [Excel outputs](../excel/README.md) and data/processed/powerbi only after validation. If a replacement raises an error, the job attempts to restore previously replaced files. This is not a crash-proof transaction. Analytics exports and quality history are independent of this rollback.

## Troubleshooting

| Exit | Meaning | Action |
|---|---|---|
| 0 | Report files updated | Review any warnings in the Quality sheet |
| 1 | Execution error | Check the last stage and exception class under logs/automation, close locked files and verify database availability |
| 2 | Failed quality gate or invalid command arguments | Read data/processed/quality/report.md or check the year |
| 3 | Job lock unavailable | Wait for the active job to finish and check folder access |

Each started job has a UTC-named JSON log. The lock file can remain after a run. Windows releases the lock on process exit. Logs omit credentials and raw exception text. If startup fails before logging, check the project path and Python environment. No scheduling, cloud publishing or email delivery is configured.

