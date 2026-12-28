# FDE Handover Package

## 1. System & Repository Map

| Area | Artifact | Owner use |
|---|---|---|
| Repository entry point | `readme.md` | Repository purpose and local usage. The current README file is the primary orientation document. |
| CI quality gate | `.github/workflows/ci.yml` | Runs Ruff and `pytest -v` on pushes and pull requests to `main`. It is the only automated repository check currently evidenced. |
| Bronze validation | `validator.py` | Validates `email` and `amount`, writes valid rows to Silver, and writes exact quarantine reasons for invalid rows. |
| Pipeline orchestration | `pipeline.py` | Runs Bronze validation, Silver processing, Silver handoff validation, Gold aggregation, and structured lifecycle events. |
| Structured logging | `logger.py` | Emits one UTF-8 JSON object per stderr line with `timestamp`, `level`, `correlation_id`, `stage`, and `event`. |
| Gold aggregation | `gold_summary.py` | Converts Silver `amount` values to floats, counts rows, rounds totals and averages, and writes Gold JSON. |
| Unit and boundary tests | `tests/test_unit_validator.py`, `tests/test_gold_summary.py`, `tests/test_contract_boundaries.py` | Verify row validation, empty and malformed Gold inputs, exact quarantine output, and Silver-to-Gold contract behavior. |
| Batch integration tests | `tests/test_integration_batch.py`, `tests/test_observability.py` | Verify a complete batch and the structured event/correlation contract. |
| Integration contract | `docs/contract_silver_to_gold.md` | Exact Silver input, quarantine behavior, Gold output, error handling, and invariant definitions. |
| Observability contract | `docs/observability_schema.md` | Required JSON fields, exact event names, redaction rules, and failure codes. |
| Security architecture | `docs/security_architecture.md` | GCP trust boundaries, passwordless OIDC flow, and least-privilege IAM matrix. |
| Production operations | `docs/runbook.md` | Triage, common failure fixes, safe retry procedure, and local fallback. |
| Decisions | `docs/decisions.md` | Production target and passwordless CI/CD ADRs. It contains Azure-runbook wording that conflicts with the GCP architecture; GCP is the intended target for handover. |
| Reliability and scaling | `docs/reliability_and_scaling.md` | RPO/RTO, recovery, scaling triggers, and distributed-infrastructure guardrails. |
| AI threat model | `docs/ai_threat_model.md` | Proposed quarantine triage agent threat model; no implementation is present. |
| Product PRD / initiatives | `docs/product_vision_and_prd.md` and `docs/initiatives.md` | Intended product and delivery records. They were not present on this branch at handover and must be recovered or recreated before owner sign-off. |

The primary run contract is a finite Python batch: Bronze CSV in, Silver CSV
and `quarantine.csv` beside it, then Silver handoff validation and Gold JSON
out. The pipeline does not provide transactional writes or deduplication.

## 2. Access, Secrets & Ownership Transfer

Transfer the following ownership and permissions. Never export or copy secret
values as part of handover.

| System | Required transfer |
|---|---|
| GitHub repository | Add the receiving engineer(s) with repo write/admin rights appropriate to their role; transfer maintainer/break-glass ownership; confirm Actions secrets and variables do not contain runtime data or static credentials. |
| GitHub Actions | Transfer workflow ownership and GCP OIDC setup responsibility. The deployment workflow must remain restricted to repository `greg-kania/fde-sandbox` and branch `main`, with `id-token: write`. |
| GCP project | Grant the receiving owner only project access needed to administer approved resources. Separate deployer and runtime identities; do not share service-account keys. |
| CI Deployer Service Account | Transfer `roles/artifactregistry.writer` only on the approved registry, scoped Cloud Run deploy permission, and `roles/iam.serviceAccountUser` only on the pipeline runtime service account. No Bronze/Silver/Gold or secret access. |
| Pipeline Runtime Service Account | Grant read/view only on approved Bronze prefixes; write/create only on Silver and Gold; one narrowly scoped Secret Manager accessor role if a runtime secret is required; and log-writer access. No Storage Admin, project Owner/Editor, secret-listing/admin, or unrelated-bucket access. |
| GCS | Transfer Bronze, Silver, and Gold bucket administrator roles to named custodians only. Enable and verify Bronze object versioning/soft delete, approved retention, and least-privilege object IAM. |
| Secret Manager | Record secret names and version ownership, but not values. Transfer access to the exact runtime secret resource and rotation responsibility. Never place values in source, Actions variables, logs, or image layers. |
| Operations and data | Assign one data owner, one pipeline owner, one incident contact, and one authorized delivery approver. Document the restricted workflow used to inspect quarantined PII. |

Before closeout, the outgoing owner must leave the receiving owner an access
matrix showing account identities, role scope, approval owner, and revoke
date. Remove obsolete direct user grants and static keys after verifying the
receiving owner can run the CI and approved operational procedures.

## 3. Unassisted Dry-Run & Written Sign-Off Protocol

The receiving owner must complete this checklist alone, in writing, before
production ownership is accepted.

1. Start with a clean Python 3.10 environment:
   `source .venv/bin/activate && pytest -v`.
   - [ ] All tests pass.
   - [ ] Ruff passes with `ruff check .`.
   - [ ] Record command output and the commit SHA.

2. Confirm the CI quality gate:
   - [ ] Open one non-code branch or documentation-only pull request.
   - [ ] Confirm PR [#1-style] CI runs `ruff check .` and `pytest -v`.
   - [ ] Confirm no merge occurs until both checks pass.
   - [ ] Confirm branch protection is enabled on `main`; if not, do not sign off.

3. Prepare an approved, synthetic Bronze fixture containing:
   - [ ] One valid email and positive amount.
   - [ ] One invalid email.
   - [ ] One non-numeric or non-positive amount.
   - [ ] A SHA-256 checksum recorded outside the fixture.

4. Use the runbook's manual fallback from `docs/runbook.md` in an approved
   restricted work directory:
   - [ ] Create a fresh work directory and a fresh `correlation_id`.
   - [ ] Run `run_pipeline(...)` with separate Silver and Gold paths.
   - [ ] Confirm one valid Silver row and one row for each quarantine reason.
   - [ ] Confirm no invalid row appears in Silver.
   - [ ] Confirm Gold `row_count`, `total_amount`, and `avg_amount` match an
     independent calculation.
   - [ ] Confirm `pipeline_started`, `stage_completed`, and
     `pipeline_completed` events share the same correlation ID.

5. Verify observability and redaction:
   - [ ] All log records are one-line, valid UTF-8 JSON.
   - [ ] No email address, raw CSV row, secret, stack trace, or exception
     message appears in logs.
   - [ ] `pipeline_failed` emits only stable `error_type` and `error_code`
     values.

6. Execute the safe-retry protocol:
   - [ ] Confirm no `pipeline_completed` event before a retry.
   - [ ] Identify the original Bronze generation/checksum.
   - [ ] Verify no overlapping execution is already publishing the same batch.
   - [ ] Use fresh work/output paths and a new correlation ID.
   - [ ] Compare Silver, quarantine, and Gold artifacts before promotion.
   - [ ] Stop and reconcile if the prior output was already delivered.

7. Execute a recovery/ownership exercise:
   - [ ] Restore a known Bronze test object or generation.
   - [ ] Replay Silver/Gold and verify the independent totals.
   - [ ] Confirm the receiving owner can locate failures by correlation ID.
   - [ ] Confirm access to the runbook and restricted data owner.
   - [ ] Record completion time and verify it against Bronze RTO 1 hour and
     Silver/Gold replay targets in `docs/reliability_and_scaling.md`.

8. Validate GCP/CI prerequisites only in an approved non-production project:
   - [ ] Repository and branch-scoped OIDC trust is configured.
   - [ ] CI uses no static service-account JSON key.
   - [ ] Runtime and deploy identities are distinct.
   - [ ] IAM grants match the least-privilege matrix.
   - [ ] Bronze versioning and soft delete are enabled.
   - [ ] No secret value appears in source, workflow variables, logs, or image.

**Written sign-off record:** the receiving owner must record date, commit SHA,
test/CI output link, fixture checksum, correlation ID, independent Gold
result, IAM review owner, recovery elapsed time, remaining risks, and their
explicit statement:

> I completed the handover checklist without assistance. I can operate,
> troubleshoot, retry, and escalate `fde-sandbox` within the documented
> boundaries.

Any unchecked critical item blocks sign-off. "No live GCP deployment" is not
acceptable as a sign-off substitute until the owner formally accepts that
limitation in writing.

## 4. Open Backlog, Known Limitations & Open Risks

- **Not built:** a live GCP Cloud Run Job, GCS Bronze/Silver/Gold bindings,
  deployment trigger, or production Terraform/infrastructure-as-code.
- **Not enforced:** branch protection on `main`, even though CI exists.
- **Deployment documentation conflict:** `docs/runbook.md` and
  `docs/decisions.md` contain Azure Container Apps/Monitor and Key Vault
  wording, while `security_architecture.md` and the intended GCP handover
  specify Cloud Run and GCP Secret Manager. GCP reconciliation is required
  before production deployment.
- **AI status:** `docs/ai_threat_model.md` exists, but the AI quarantine
  triage agent and MCP tools are not implemented.
- **Product records:** `docs/product_vision_and_prd.md` and
  `docs/initiatives.md` were not present on this handover branch and must be
  recovered or recreated.
- **Not built:** live GCS storage adapters, scheduled/triggered execution,
  bounded retry automation, or run-specific production object promotion.
- **Not built:** an approval UI or automated supplier notification workflow.
- **Data risk:** Silver, Gold, and `quarantine.csv` writes are
  overwrite-oriented and not transactional. Concurrent runs for the same
  output paths can overwrite or publish partial results.
- **Recovery risk:** Bronze versioning/soft delete, production log retention,
  and object retention have not been evidenced in a live project.
- **Scale risk:** the pipeline is process-local and streaming-row logging may
  become a bottleneck for 10x files and 100x volume.
- **Contract gap:** the pipeline implementation does not load Gold from a
  pre-existing Silver file without overwriting output and may raise stable
  process failures as documented.
- **Security risk:** IAM matrix and passwordless OIDC are architecture, not
  proof of an active GCP deployment.
- **Operational risk:** a stale or ambiguous correlation ID must not be reused
  for retries, and raw PII/quarantine inspection requires an approved process.

## 5. Solo Delivery Support & Escalation Protocol

The receiving owner may work autonomously for **60 minutes** on one
bounded incident or delivery blocker. At 60 minutes, or immediately for
suspected secret exposure, customer-data exfiltration, destructive storage,
failed production delivery, or active production outage, stop changes and
escalate. Do not silently retry or attempt a workaround that changes the
input or published Gold artifact.

Use this escalation ticket template:

```text
Time started:
Time-box status: <=60 min / exceeded
Severity:
Repository/commit SHA:
Correlation ID:
Pipeline stage / event:
Stable error code:
Observed metric:
Bronze object generation/checksum:
Silver/quarantine/Gold artifact location:
Actions attempted (no secrets or PII):
Customer impact:
Current change freeze/release state:
Requested specialist:
```

| Specialist | Escalate for | Required contact |
|---|---|---|
| Pipeline/data owner | Validation, Silver/Gold disagreement, quarantine interpretation, replay correctness | Name: ___ / Channel: ___ / Response target: ___ |
| GCP/platform owner | Cloud Run, GCS, IAM, Secret Manager, Workload Identity, or deployment configuration | Name: ___ / Channel: ___ / Response target: ___ |
| GitHub/CI owner | Branch protection, Actions, OIDC trust, or quality-gate failure | Name: ___ / Channel: ___ / Response target: ___ |
| Security/privacy owner | PII exposure, secret leak, unauthorized access, or MCP/AI incident | Name: ___ / Channel: ___ / Response target: ___ |
| Data/delivery approver | Gold promotion, supplier notification, or reconciliation decision | Name: ___ / Channel: ___ / Response target: ___ |
| Executive incident lead | Sustained outage, missed RTO, regulatory/compliance impact, or cross-team blocker | Name: ___ / Channel: ___ / Response target: ___ |

The fallback owner must preserve the correlation ID, input checksum, raw
approved fixture location, Silver/quarantine/Gold artifacts, and command
output only in approved restricted storage. Escalation messages must contain
no raw supplier rows, email addresses, secrets, or exception text.
