# Production Operations Runbook

## 1. Triage from Logs

In the Azure Monitor workspace receiving the Container Apps Job's console
logs, find recent failures. The pipeline writes one JSON object per line to
stderr; Azure Monitor stores the console text in `Log_s`.

```kusto
ContainerAppConsoleLogs_CL
| where TimeGenerated > ago(24h)
| extend log = parse_json(Log_s)
| where tostring(log.level) == "ERROR"
| project TimeGenerated,
          correlation_id = tostring(log.correlation_id),
          stage = tostring(log.stage),
          error_type = tostring(log.error_type),
          error_code = tostring(log.error_code)
| order by TimeGenerated desc
```

Copy the failed run's `correlation_id` and trace all its events:

```kusto
let run_id = "PASTE-CORRELATION-ID";
ContainerAppConsoleLogs_CL
| where TimeGenerated > ago(24h)
| extend log = parse_json(Log_s)
| where tostring(log.correlation_id) == run_id
| project TimeGenerated, log
| order by TimeGenerated asc
```

Use the `stage`, `error_type`, and `error_code` from `pipeline_failed` to
identify where to act. Confirm whether the run emitted `pipeline_completed`
before treating it as unsuccessful. Do not put raw rows, email addresses,
secrets, or exception messages into logs or incident notes.

## 2. Common Failure Modes & Fixes

| Signal / condition | Next actions |
|---|---|
| `row_quarantined` events or `pipeline_completed` with `quarantine_count > 0` | The batch can complete with bad records quarantined. Check the event `reason` and aggregate counts; do not search logs for row contents. Review the source CSV through the approved restricted-data workflow, correct the source data (`email` must contain `@`; `amount` must convert to a number greater than zero), and submit a corrected input as a new run. Preserve the original input and quarantine artifact for audit. |
| `pipeline_failed`, stage `bronze_to_silver` or `silver_handoff`, with a schema-related `ValueError` | Check the CSV header against the required exact columns `email` and `amount`. Restore a missing/renamed column at the producer or approve and implement a schema change before rerunning; do not silently rename or drop fields in production. Confirm the input has a header row. |
| `pipeline_failed` with `FileNotFoundError` or an input/output access error | Verify the triggering object exists and that the job's mounted path or storage binding points to the expected location. Check managed identity/storage permissions and volume configuration; restore access or correct the trigger path, then retry with an unchanged, verified input. |
| Deployment reports a missing/unavailable secret or Key Vault reference | Verify the Container Apps Job's managed identity is enabled and has the least-privilege secret-read role on the correct Key Vault, and that the configured secret reference/version is available. Do not print or copy the secret into logs, shell history, or the image. Restart/retry only after the reference resolves. The Python batch itself reads file paths; storage/authentication integrations may be deployment-side dependencies. |
| Gold-stage `pipeline_failed` or no `pipeline_completed` event | Check the Gold output location and permissions. The Gold writer overwrites its specified JSON path, so treat an existing file as potentially written even if the completion event is absent. Follow the safe re-run procedure before retrying. |

## 3. Safe Re-run & Idempotency Check

Before retrying:

1. Trace the original `correlation_id` and confirm there is no
   `pipeline_completed` event. If one exists, verify and deliver that run's
   Gold output instead of rerunning.
2. Check the persisted Gold output, Silver CSV, and `quarantine.csv`; a failed
   run may have written some or all of them before failing. Preserve artifacts
   needed for investigation.
3. Confirm the input object/version is the intended same batch (use its
   storage version or checksum), not a new or already-consumed input.
4. Prevent overlapping executions for the same batch. The pipeline overwrites
   Silver, Gold, and the fixed `quarantine.csv` beside Silver; it does not
   provide transactional writes or deduplication.
5. Use a fresh, run-specific work/output directory and a new `correlation_id`
   for each retry attempt. Compare/review the new Gold JSON, then promote it
   once to the approved delivery location. Do not reuse a published Gold path
   unless overwriting has been explicitly approved.

If output was already delivered, stop and reconcile with the data owner before
publishing another summary.

## 4. Manual Fallback Procedure

Use this when cloud automation is unavailable and an approved local copy of
the input CSV and production Python dependencies are available. Run from the
repository root. Set `INPUT_CSV` to the secured input file and `DELIVERY_DIR`
to the approved destination; use a new incident-specific destination so this
procedure cannot overwrite a previously delivered summary.

```sh
cd /path/to/fde-sandbox
source .venv/bin/activate

INPUT_CSV=/secure/path/to/input.csv
DELIVERY_DIR=/secure/delivery/incident-123
WORK_DIR="$(mktemp -d)"
mkdir -p "$DELIVERY_DIR"
cp "$INPUT_CSV" "$WORK_DIR/input.csv"
shasum -a 256 "$WORK_DIR/input.csv"

CORRELATION_ID="$(python -c 'import uuid; print(uuid.uuid4())')"
python -c 'import json, sys; from pathlib import Path; from pipeline import run_pipeline; result = run_pipeline(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), correlation_id=sys.argv[4]); print(json.dumps(result))' \
  "$WORK_DIR/input.csv" \
  "$WORK_DIR/silver.csv" \
  "$WORK_DIR/gold.json" \
  "$CORRELATION_ID"

test -s "$WORK_DIR/gold.json"
cat "$WORK_DIR/gold.json"
cp "$WORK_DIR/gold.json" "$DELIVERY_DIR/gold-$CORRELATION_ID.json"
```

The command emits structured JSON logs to stderr and prints the Gold summary
to stdout. Retain the correlation ID, input checksum, Gold JSON, `silver.csv`,
and `quarantine.csv` in approved restricted storage. Verify the Gold JSON
against the expected batch before delivery; transmit only through the
approved delivery channel. The `WORK_DIR` is deliberately retained for
reconciliation—remove it later using the approved secure-data cleanup
procedure.
