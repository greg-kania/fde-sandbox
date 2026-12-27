# Reliability and Scaling

This document defines recovery targets and scaling guardrails for
`fde-sandbox` deployed as GCP Cloud Run Jobs. Bronze, Silver, Gold, and
retry artifacts must use immutable or unique run-specific object names.
Existing fixed output paths may be overwritten and are not a replacement for
durable, transactional delivery.

## 1. RPO / RTO Targets & Recovery Strategy

| Data or dependency | RPO target | RTO target | Recovery mechanism |
|---|---|---:|---|
| Bronze (immutable raw input) | 15 minutes: object versioning or soft-deleted versions must preserve writes within the target window. | 1 hour | Restore the correct version or soft-deleted object in GCS, record its generation/checksum, and start a fresh job execution with the restored object and a new run `correlation_id`. Do not accept an overwritten or unrelated latest object. |
| Silver / Gold (deterministic derived outputs) | 15 minutes or the last successfully completed run, whichever is shorter. Reprocessing must not rely on a previously published partial result. | Silver 1 hour; Gold 2 hours | Select the exact Bronze object version used by the lost run, rerun Bronze→Silver→handoff→Gold, and verify counts and aggregate values. Publish Silver and Gold only after review. Because the pipeline is deterministic and the contract defines validation, quarantine, and aggregation, no backup copy of Silver or Gold is authoritative. |
| Quarantine CSV | The last successfully completed run, with no greater than 15-minute data loss from the raw Bronze source. | 1 hour | Recreate quarantine deterministically from the same Bronze version. Preserve each generation, original run artifact, and error reason until the reprocessing and supplier investigation are reconciled. |
| Compute / configuration | Zero loss of source or configuration: Git commit and CI state are recoverable immediately. Runtime state is intentionally nonpersistent. | 30 minutes for a redeploy; 1 hour for a full regional service outage | Redeploy the approved container image from GitHub Actions on the protected `main` branch using Workload Identity Federation. Restore job configuration from reviewed infrastructure-as-code or a protected deployment manifest. Attach the runtime service account with only the Bronze read, Silver/Gold write, Secret Manager read, and logging permissions specified in `security_architecture.md`. |
| Secrets and delivery dependencies | Last approved secret or configuration version, with no stale override that can send or publish incorrect data. | 30 minutes | Restore the pinned Secret Manager secret version or re-enable the secret binding for the runtime service account. Confirm identity bindings and object permissions before retrying. Never copy secrets into the image or logs. |

Operational recovery rules:

1. Enable GCS object versioning and soft delete for the Bronze bucket. Set
   Bronze object retention long enough to meet incident investigation and
   RPO needs, and protect it from bucket-wide overwrite or deletion roles.
2. Trace the original run through `correlation_id`, `pipeline_failed`, and
   `pipeline_completed` events. Never retry from unknown or mutated input.
3. Before a retry, preserve the original input generation/checksum, Silver,
   quarantine, Gold, and new run identifiers. Use a fresh work directory and
   run-specific object names.
4. Cloud Run Jobs must have bounded retry behavior. The pipeline is
   overwrite-oriented and not transactionally atomic, so retries must occur
   only after checking whether the prior run completed or published output.

Quarterly recovery exercises must restore a Bronze generation, replay one
successful batch and one quarantined batch, verify Silver/Gold results, and
redeploy the job from Git. An exercise passes only if it meets the targets
above and proves that no PII or secrets entered logs or incident artifacts.

## 2. 10x Scaling Bottleneck Analysis

| Scenario | Bottleneck | Observable Metric / Trigger | Simplest Pragmatic Fix |
|---|---|---|---|
| 10x larger CSV files | Sequential Python I/O and local-disk or memory pressure can make a single execution exceed Cloud Run Job limits before the final `stage_completed` event. The standard-library CSV path already avoids a heavier in-memory library, but one process still retains its outputs and may hit memory or ephemeral-disk limits. | `duration_ms` rises roughly linearly; container memory utilization reaches 85% or higher; ephemeral-disk utilization reaches 80%; job timeout or OOM is observed; `pipeline_failed` reports an access or process-level exception. | Increase the smallest Cloud Run Job memory/CPU tier sufficient for measured peak usage; increase timeouts; use run-specific local staging paths and stream Silver/quarantine writes. Test the next 10x representative file and set a hard size guardrail before adding distributed processing. |
| 10x concurrent batch runs | Shared fixed paths, object overwrite, GCS IAM/request pressure, Cloud Run concurrency/quota, and log-volume pressure can combine into duplicate, partial, or out-of-order delivery. | Duplicate/overlapping `correlation_id` activity for the same input; GCS 429/503 responses; execution throttling or quota errors; rising `duration_ms`; `pipeline_failed` at Bronze/Silver/Gold stage; Cloud Run concurrent-execution limit reached. | Assign unique work and output prefixes per run, disallow overlapping runs for the same Bronze generation, and cap concurrent executions to the measured Cloud Run quota. Add exponential-backoff retry for transient GCS failures and bounded queueing. Promote outputs through an explicit, unique checkpoint instead of overwriting shared paths. |
| 100x volume | The single-process, local-filesystem model becomes dominant: CSV parse and validation duration, row-by-row quarantine logging, storage round trips, container disk, and serial result delivery consume the available execution window. | P95 batch duration exceeds 1 hour or its stage deadline; more than 10 million rows per run; memory exceeds 85%; disk exceeds 80%; GCS or logging 429/503 rates persist; a 10x input test already requires the largest practical Cloud Run tier. | Split input into bounded object/row partitions, process each partition as an independent Cloud Run Job execution, write partitioned Silver/quarantine artifacts, and add an idempotent fan-in stage for Gold only after partition invariants pass. Keep jobs small and correlative; use a manifest and generation checksum for reconciliation. Do not introduce Spark/Dataflow or Kubernetes until the guardrails in Section 3 are continuously met. |

Measure these triggers with the structured `correlation_id`, stage counts,
durations, and `pipeline_failed` events. Scaling changes must be load-tested
against representative PII-redacted fixtures and must preserve exact row
counts, quarantine reasons, and rounded Gold aggregates.

## 3. Anti-Over-Engineering Guardrails

Distributed infrastructure is not justified by peak marketing volume or an
anticipated future requirement. Adopt it only after the current architecture
fails a measurable threshold and a simpler vertical, partition, or queueing
fix has been evaluated.

| Technology | Explicit introduction threshold |
|---|---|
| Kubernetes | Introduce Kubernetes only if Cloud Run Jobs has been measured against the workload and cannot meet the need for at least 50 sustained concurrent batch executions, one-hour class service objectives, or a workload requiring more than 4 local worker-side jobs with stateful orchestration. Kubernetes also requires a dedicated platform owner, at least 3 production services or recurring upgrade needs, a defined cluster SLO, and a demonstrated 2x cost and operational benefit over Cloud Run plus GCS partitioning. Do not use Kubernetes for one executable, scheduled batch. |
| Kafka | Introduce Kafka only if Pub/Sub or GCS event delivery cannot support more than 10,000 durable source events per minute for 30 consecutive days, and the system needs replayable long-retention event streams, ordered per-key partitions, or exactly-once-style stream processing across multiple consumers. The threshold requires a production-backed 30-day need, not a prototype or projected peak. A simple work queue, GCS manifest, and Cloud Tasks/Job scheduling remain the default. |
| Distributed Spark / Dataflow | Introduce distributed data processing only if a single run consistently exceeds 100 million rows or 50 GB of CSV input, exceeds the largest cost-effective Cloud Run Job memory/CPU/disk limits for 7 consecutive runs, or cannot meet a verified 2-hour end-to-end batch SLO after partitioned Cloud Run and a fan-in Gold stage. Streaming or multi-source joins must also be required. For the current CSV validation and two-column aggregation contract, partitioned batch jobs and a single merge step should remain sufficient below this threshold. |

Before introducing any guardrail exception:

- record the failed metric and period for at least 30 days;
- demonstrate that a larger Cloud Run tier or partitioned execution fails;
- document cost, security, recovery, and ownership tradeoffs;
- prove that the added platform preserves the existing Silver contract, Gold
  rounding, quarantine behavior, PII redaction, and `correlation_id`
  traceability;
- obtain an architectural decision and update this document with the new
  measured service limit.
