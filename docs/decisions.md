DEC-001: validator uses csv instead of pandas because of its speed
DEC-002: error rows go to quarantine.csv in orderr not to stop the batch

## ADR-003: Production target — Azure Container Apps Jobs

### Context

`fde-sandbox` runs a finite Bronze→Silver→Gold batch: validate input rows,
write valid records to Silver, quarantine invalid records, validate the
handoff, and produce a Gold summary. Runs may be scheduled or triggered on
demand. The pipeline emits structured JSON lifecycle, stage, quarantine, and
failure events.

### Options considered

| Option | Pros | Cons |
|---|---|---|
| Azure Container Apps Jobs | Runs finite containerized work on a schedule or event trigger; scales to zero between runs; supports retries and job execution history. | Requires a container image and job/trigger configuration; startup and platform setup add operational complexity. |
| Serverless Function | Event-driven with little infrastructure management; scales automatically for small workloads. | Function execution limits and runtime model can constrain longer or resource-intensive batches; packaging and local-file handoffs require adaptation. |
| Always-on VM | Full runtime and filesystem control; straightforward for an existing script. | Incurs ongoing cost while idle; requires OS patching, process supervision, scaling, and recovery management. |

### Decision and rationale

Use **Azure Container Apps Jobs** as the production deployment target. A job
matches the finite, independently executable batch and supports both scheduled
and event-triggered execution without keeping compute running when idle. It can
package the existing Python pipeline and its dependencies consistently, while
job execution status and retries complement the pipeline's structured
`pipeline_started`, `stage_completed`, `pipeline_completed`, and
`pipeline_failed` logs.

Inject secrets at runtime from **Azure Key Vault** (or the deployment
environment's equivalent Secret Manager) using a managed identity. Grant only
the job identity the required secret-read permissions; do not bake secrets
into the image, source, or logs.

### Consequences / risks

- The pipeline must be packaged as a container and its input/output storage
  must be made available to each job execution; local paths alone are not
  durable shared storage.
- Configure retry behavior with idempotent output handling to avoid duplicate
  or partial results after a retry.
- Validate trigger delivery, concurrency limits, execution timeouts, and
  retention of logs and job history for operational needs.
- Container image build, registry access, identity permissions, and Key Vault
  availability become deployment dependencies.
- Scale-to-zero reduces idle compute cost, but startup latency and per-run
  resource limits remain tradeoffs to monitor.

## ADR-004: Passwordless CI/CD via GCP Workload Identity Federation (OIDC)

### Options considered

| Dimension | Static service-account JSON key | Workload Identity Federation (OIDC) |
|---|---|---|
| Credential lifetime | Long-lived key can remain usable until revoked or rotated. | GitHub receives short-lived OIDC credentials exchanged for short-lived GCP access; no downloadable key persists. |
| Rotation burden | Key generation, secure storage, rotation, revocation, and leakage response are continuous operational tasks. | GCP and GitHub issue and expire exchange credentials automatically; configure trust and role bindings once. |
| Blast radius | Any leak exposes the full service-account key identity until detected and revoked. | Trust is scoped to the OIDC provider, repository, and `main` branch, and impersonation is limited to the CI Service Account role. |
| Enterprise org-policy compatibility | Often incompatible with `iam.disableServiceAccountKeyCreation`; static-key creation, distribution, and storage are disallowed or unacceptable. | No service-account JSON key is created, so it works with key-creation restrictions and supports auditable branch-scoped federation. |

### Decision

Use GCP Workload Identity Federation with GitHub OIDC for CI/CD. This repository
**must not create, store, export, or use static service-account JSON keys**.
GitHub Actions must use `google-github-actions/auth@v3`, restricted to
`greg-kania/fde-sandbox` and the `main` branch, and impersonate only the
designated CI Deployer Service Account. Runtime Cloud Run Jobs must use their
own attached Pipeline Runtime Service Account rather than CI credentials.
