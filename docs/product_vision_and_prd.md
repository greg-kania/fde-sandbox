# Product Vision & PRD

## 1. Problem Statement & Challenged Ask

Operations teams manually reconcile malformed supplier CSVs, separate
invalid rows, correct their own totals, and assemble a report before
communicating exceptions. The business need is to make one submitted batch
repeatable and auditable: validate the Bronze input, quarantine bad rows
without stopping the batch, produce verifiable Silver data, and publish a Gold
summary with exact row count, total, and average.

We challenged the initial request for a real-time streaming dashboard and
supplier-specific intervention platform. It broadened scope before the core
batch contract was reliable and implied Kafka-style infrastructure. For v1,
the product is a scheduled or on-demand GCP Cloud Run batch with Bronze
inputs, Silver/quarantine outputs, and a deterministic Gold JSON summary.
Real-time dashboards and automated notifications remain follow-on products.

## 2. Product Vision & Measurable Success Criteria (`SC-1` to `SC-3`)

**Vision:** A supplier-data validation product that turns each Bronze CSV into
trusted Silver rows and a reviewable Gold report with no manual spreadsheet
reconciliation.

| Success criterion | Baseline | V1 target |
|---|---:|---:|
| **SC-1 — Reconciliation throughput:** Median elapsed time from approved CSV arrival to published Gold summary. | 120 minutes, including manual review and spreadsheet calculation | 10 minutes or less for batches up to 10x the current baseline size |
| **SC-2 — Automated validation correctness:** Percentage of valid and invalid rows classified exactly according to the Silver contract. | 92% by manual spot review, with inconsistent quarantine reasons | 100% on the contract test corpus and at least 99.9% across production batches |
| **SC-3 — Reconciliation effort:** Percentage of successfully delivered batches that require no manual row/total correction after automated processing. | 70% | 95% or more |

## 3. Functional Requirements (`FR-1` to `FR-4`)

1. **FR-1 — Bronze-to-Silver validation. Traces to SC-1 and SC-2.** Accept a
   UTF-8 CSV, validate `email` contains `@`, and validate `amount` is numeric
   and greater than zero. Preserve valid rows verbatim in Silver and preserve
   invalid rows with `error_reason` in quarantine.
   **Acceptance:** The contract test corpus yields zero invalid rows in Silver,
   one quarantine record per failed row, exact quarantine reason strings, and
   continued processing after each failure.

2. **FR-2 — Silver handoff validation. Traces to SC-2.** Before Gold
   aggregation, verify the Silver header and row invariants required by the
   integration contract.
   **Acceptance:** Valid fixtures with exact `email,amount` columns and
   positive numeric amounts pass; missing headers or invalid Silver amounts
   produce `SILVER_SCHEMA_VIOLATION` or `SILVER_ROW_VIOLATION` and do not enter
   Gold.

3. **FR-3 — Gold summary generation. Traces to SC-1 and SC-3.** Read only
   valid Silver rows and write and return `row_count`, `total_amount`, and
   `avg_amount`, using duplicate-preserving row counts and two-decimal
   rounding.
   **Acceptance:** For a fixture with rows 10.50 and 4.50, output exactly
   `{"row_count": 2, "total_amount": 15.0, "avg_amount": 7.5}`; an empty valid
   Silver file outputs `0.0` for all numeric fields.

4. **FR-4 — Run traceability and safe retry. Traces to SC-1 and SC-3.** Assign
   one `correlation_id` per execution, emit lifecycle and quarantine events,
   and support an unchanged-input retry with run-specific work/output paths.
   **Acceptance:** Every pipeline log line for a run shares its
   `correlation_id`; a completed run is not rerun; and a retry identifies the
   original Bronze generation/checksum and creates a new correlation ID.

## 4. Non-Functional Requirements (`NFR-1` to `NFR-4`)

- **NFR-1 — Performance.** A normal run up to the current baseline volume must
  complete its Bronze, Silver, handoff, and Gold stages in 10 minutes or less
  at P95. A 10x representative fixture must complete within Cloud Run limits
  and trigger the documented scaling thresholds if it approaches memory, disk,
  duration, or quota limits.

- **NFR-2 — Security.** GitHub Actions deployment must use repository-and-
  branch-scoped GCP Workload Identity Federation; no static service-account
  JSON key is permitted. The runtime identity may read only approved Bronze
  objects and assigned secrets and create only Silver/Gold objects. Raw PII,
  secrets, CSV rows, and exception messages must never appear in logs or
  Gold; test coverage must scan emitted logs for forbidden values.

- **NFR-3 — Reliability.** Bronze RPO is 15 minutes and RTO is 1 hour;
  derived Silver and Gold must be replayable from the exact Bronze generation
  with Silver RTO 1 hour and Gold RTO 2 hours. Cloud Run Jobs must support
  bounded, idempotency-aware retry and a quarterly recovery exercise that
  restores Bronze and redeploys the job from Git.

- **NFR-4 — Observability.** Every log line must be valid UTF-8 JSON on one
  line and include `timestamp`, `level`, `correlation_id`, `stage`, and an
  allowlisted `event`. The run must expose quarantine counts and reasons,
  stage durations, Gold aggregates, and stable `error_type`/`error_code`
  values without raw row content. An operator can return every event for one
  run using only the correlation ID.

## 5. Explicit Out-of-Scope List

1. Real-time CSV streaming, Kafka, or Pub/Sub-driven per-row processing.
2. A live operational dashboard or interactive supplier-management UI.
3. Autonomous LLM tool use, including any LLM-authored write to Gold, direct
   supplier email, or schema pull request merge.
4. Supplier contact lookup, notifications, dispute resolution, or account
   remediation.
5. Currency conversion, grouping/deduplication, schema inference, or
   transformation of extra Silver columns.
6. Distributed Spark/Dataflow processing and Kubernetes orchestration for v1.
7. Transactional overwrite or cross-system delivery of published Gold output.
