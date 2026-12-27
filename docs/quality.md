# Quality operations

Run `.\.venv\Scripts\python.exe -m energyflow.quality` from the project root after the complete 2020–2025 warehouse is available. The full warehouse CLI runs it automatically after a successful load or recheck. Single-year commands leave the full check to the operator. A failed warehouse command records its error in audit.runs and exits before monitoring. Run the standalone check to assess the most recent pipeline status after a failure. No scheduled tasks, credentials or notification destinations are configured.

## Decisions and thresholds

The monitor takes the warehouse advisory lock, uses a repeatable-read snapshot and records thresholds for each run. Checks use inclusive counts in [quality.toml](../config/quality.toml). The first number triggers a warning, the second fails the check. Rules with no override fail on the first issue. Negative prices are valid. A three-standard-deviation daily price departure from the preceding 30 days is a review flag. It never automatically deletes or changes a price.

Pass and warning statuses exit with code 0. A failed rule exits with code 1 after reporting. Execution errors raise an exception and stop the command. An evaluation error is recorded separately from data failures. Completed annual warehouse transactions remain intact. Always check history for the latest attempt, including errors, before using latest, which shows the most recent completed evaluation.

The archive must end at the last German delivery hour of 2025. A separate warning appears after 168 hours without a successful warehouse run, including single-year rechecks. The monitor evaluates freshness when invoked. It does not poll upstream websites.

## Metrics

Completeness and consistency are separate equal-weight averages of the relevant checks. Each check earns 100 × max(0, 1 − issues / population). An interval coverage issue represents a timestamp with a missing or unexpected row count. The trade checks separately count missing partner intervals and incomplete reporting hours. The overall completeness score is a composite and cannot be interpreted as the percentage of all fields populated. Repairs, anomalies, freshness and integrity checks are reported separately. A failure takes precedence over any score.

Existing trade gaps for Belgium, Norway and Sweden have an explicit time-window baseline. Any gap outside those windows fails. Filled nuclear zeroes and derived residual-load readings remain visible. The residual-load check allows 1.5 MWh of observed source variation for published values and 0.001 MWh for calculated values. Source coverage and hourly reconciliation use the warehouse's existing validation logic.

## Reporting and investigation

Use [quality.sql](../analytics/sql/quality.sql) in DBeaver or connect Power BI to the quality schema. The same six views are exported to data/processed/quality with a Markdown report.

| View | Purpose |
|---|---|
| history | One row per monitoring attempt with scores and failure counts |
| latest | Current evaluated rules and their thresholds |
| trends | Issue counts and changes from the previous observation of the same rule |
| investigation | Up to ten sample records per rule and run by default |
| trade_gaps | All contiguous missing partner intervals with exclusive UTC end times |
| pipeline | Warehouse attempts, run durations, checked rows and errors |

For a failure, inspect the rule and samples, check affected source partitions and correct the upstream transformation if necessary. Rebuild only affected years and rerun monitoring. The monitor never fills or deletes measured values. Cache exports are local and excluded from Git.
