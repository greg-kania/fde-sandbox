# Security Architecture: GCP Cloud Run Jobs

This document describes the security boundaries for deploying `fde-sandbox`
as a GCP Cloud Run Job, with `greg-kania/fde-sandbox` builds and deployments
performed by GitHub Actions.

## 1. Trust Boundary Diagram

```mermaid
flowchart LR
    subgraph Dev["Developer / GitHub Repo"]
        D["Developer"]
        R["GitHub repository<br/>greg-kania/fde-sandbox"]
    end

    subgraph CI["GitHub Actions CI/CD"]
        W["Workflow on main"]
        WV["OIDC workload identity<br/>credential exchange"]
    end

    subgraph Runtime["GCP Runtime / Cloud Run Job"]
        J["fde-sandbox Container<br/>Cloud Run Job"]
        SA["Pipeline Runtime<br/>Service Account"]
    end

    subgraph Data["GCP Data / Secrets"]
        B[("Bronze bucket")]
        S[("Silver bucket")]
        G[("Gold bucket")]
        K["Secret Manager<br/>fde-sandbox secrets"]
    end

    D -->|"1. Code review and signed commit<br/>[developer trust boundary]"| R
    R -->|"2. main push / protected workflow<br/>[source-to-CI trust boundary]"| W
    W -->|"3. OIDC signed JWT<br/>[GitHub-to-GCP trust boundary]"| WV
    WV -->|"4. Short-lived GCP credential<br/>[identity federation boundary]"| W
    W -->|"5. Build/push image and deploy/update job<br/>[CI-to-GCP control-plane boundary]"| J
    J -. "6. Job is attached to runtime SA" .-> SA
    SA -->|"7. Download Bronze objects<br/>[runtime-to-data read boundary]"| B
    SA -->|"8. Upload validated Silver + quarantine<br/>[runtime-to-data write boundary]"| S
    SA -->|"9. Upload final Gold summary<br/>[runtime-to-data write boundary]"| G
    SA -->|"10. Read only assigned secret values at startup<br/>[runtime-to-secret trust boundary]"| K
```

Every numbered crossing is a trust boundary:

- Developer to repository: source review and branch protection.
- Repository to GitHub Actions: only the protected `main` workflow executes
  deployment credentials.
- GitHub Actions to GCP: OIDC subject and repository/branch claims must match
  the Workload Identity Provider policy.
- GitHub Actions to GCP control plane: the CI identity may deploy and publish,
  but not access Bronze/Silver/Gold data.
- Cloud Run Job to runtime identity: the attached service account is the data
  identity; no workload key or static credential is embedded in the image.
- Runtime to GCS and Secret Manager: IAM grants are bucket- or
  secret-resource-specific.

## 2. Passwordless Authentication Flow

GitHub Actions must use
[`google-github-actions/auth@v3`](https://github.com/google-github-actions/auth)
with Workload Identity Federation. The workflow must set:

- `permissions: id-token: write`
- repository `greg-kania/fde-sandbox`
- branch `main`
- a Workload Identity Provider that is restricted by the repository and branch
  through its OIDC attribute mapping and attribute condition
- no JSON key, private key, account key, or long-lived service-account secret

The flow is:

1. GitHub issues a short-lived OIDC token when a protected `main` workflow
   runs.
2. The token contains the repository and branch subject claims.
3. GCP validates the token against the configured Workload Identity Pool and
   Provider.
4. The provider authorizes impersonation of the CI Deployer Service Account
   only when the subject claim matches `greg-kania/fde-sandbox/main`.
5. `google-github-actions/auth@v3` exchanges the OIDC token for a short-lived
   GCP credential and makes it available to subsequent Actions steps.
6. The workflow pushes the image to an environment-scoped Artifact Registry
   repository and deploys or updates the Cloud Run Job with the Pipeline
   Runtime Service Account attached.
7. CI never writes Bronze/Silver/Gold objects and never reads runtime secrets
   with this flow.

The Cloud Run Job is not authenticated as GitHub or as the CI Deployer Service
Account. At execution, GCP attaches the Pipeline Runtime Service Account as
the job identity, and Application Default Credentials inside the container
resolve short-lived credentials for that identity. IAM checks then apply
directly to the runtime SA:

- it downloads only approved Bronze objects;
- it writes Silver and Gold objects;
- it reads only explicitly bound runtime secrets.

Secret values must be injected or fetched at runtime using the attached runtime
SA. Secret values must not be written to image labels, environment variables
visible in source, GitHub Actions variables, logs, or JSON key files.

## 3. Least-Privilege IAM Matrix

| Identity | Resource / scope | Exact minimal permissions | Forbidden |
|---|---|---|---|
| CI Deployer Service Account | Artifact Registry repository in the deployment project | `roles/artifactregistry.writer` on that repository only | No GCS bucket access; no Secret Manager access; no project-wide Artifact Registry admin role |
| CI Deployer Service Account | Cloud Run Jobs in the deployment region | `roles/run.developer` on the project or, where supported, the specific Cloud Run Job scope | No `roles/run.admin`, no direct job execution permission beyond the workflow's need, no runtime data access |
| CI Deployer Service Account | Pipeline Runtime Service Account | `roles/iam.serviceAccountUser` on the runtime SA only | No `iam.serviceAccounts.actAs` project-wide, no runtime SA key creation, no impersonation of unrelated identities |
| CI Deployer Service Account | GCP project and organization | No additional deployment identities or organization bindings | No `roles/owner`, `roles/editor`, `roles/resourcemanager.projectIamAdmin`, `roles/iam.securityAdmin`, or billing/admin roles |
| Pipeline Runtime Service Account | Bronze bucket | `roles/storage.objectViewer` on the Bronze bucket; grant it only to the specific bucket and approved object prefixes where bucket IAM supports that scope | No writes, deletes, bucket policy changes, or access to Silver/Gold buckets |
| Pipeline Runtime Service Account | Silver bucket | `roles/storage.objectCreator` on the Silver bucket, where the pipeline creates each object once and uses instance-local paths for processing | No object listing/reading, object deletion, bucket metadata access, or access to Bronze/Gold buckets |
| Pipeline Runtime Service Account | Gold bucket | `roles/storage.objectCreator` on the Gold bucket, where the pipeline creates each final object once | No object listing/reading, overwrite/delete permission, bucket metadata access, or access to Bronze/Silver buckets |
| Pipeline Runtime Service Account | Secret Manager secret `projects/PROJECT_ID/secrets/fde-sandbox-runtime-config` | `roles/secretmanager.secretAccessor` on that secret resource only | No access to unrelated secrets, no secret versions management, no secret value listing, no Secret Manager admin role |
| Pipeline Runtime Service Account | Secret Manager, optional delivery-secret resource | `roles/secretmanager.secretAccessor` on a separately named delivery secret only if required; otherwise no binding | No project-wide `secretAccessor`, secret creation/update/delete, or access to CI secrets |
| Pipeline Runtime Service Account | Cloud logging | `roles/logging.logWriter` at project scope or a narrowly defined log-sink scope | No log viewing/export/admin permissions, no Cloud Audit Logs configuration, no project-wide admin role |

The runtime SA must not receive GCS bucket-wide broad roles, Storage Admin,
Storage Object Admin, project Editor/Owner, Service Account User,
Workload Identity User, IAM Admin, or Secret Manager Admin. The deployer SA
must not receive storage, secret, or runtime data permissions merely to deploy
a job.
