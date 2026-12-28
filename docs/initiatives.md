# Delivery Initiatives

| ID | Initiative Name | Uncertainty / Depth | Single Target Outcome | Verification Evidence | Status (Open/Close Dates) |
|---|---|---|---|---|---|
| I0 | CI Quality Gate | Low / < 1 hr | Every proposed change to `main` is rejected unless it passes Python lint and tests. | Closed by merge PR [#1](https://github.com/greg-kania/fde-sandbox/pull/1), commit `c69592ed80ef98c556c8f4679d734ed7a06b1eff`; `.github/workflows/ci.yml` added the `ruff check .` and `pytest -v` checks on push and pull requests to `main`. | Closed 2026-12-22 |
| I1 | Walking Skeleton | Medium / 1-2 days | One supplier CSV traverses a working end-to-end Bronze→Silver→Gold pipeline and an automated quality gate before advanced features are added. | Closed by merge PR [#1](https://github.com/greg-kania/fde-sandbox/pull/1) (CI quality gate) plus merge PR [#2](https://github.com/greg-kania/fde-sandbox/pull/2), commit `58556af701821dae7f9a3323d0f15845327c2ab7`; `tests/test_contract_boundaries.py` and the CI `lint-and-test` check prove quarantine, handoff, Gold aggregation, and exact output behavior. | Closed 2026-12-22 |
| I2 | Structured Run Observability | Low-Medium / 1 day | Operators can trace one pipeline execution and diagnose its stage or failure from redacted JSON log events. | Closed by merge PR [#3](https://github.com/greg-kania/fde-sandbox/pull/3), commit `b42e5083df5e844a29afc9e49bda01e815860edc`; `tests/test_observability.py` plus the CI `lint-and-test` check verify the correlation ID, event names, required fields, and PII/secret redaction rules. | Closed 2026-12-22 |
| I3 | Production Deployment & Operations | Medium / 1-2 days | The finite batch has an approved production target and a safe operational run/recovery procedure. | Closed by merge PR [#4](https://github.com/greg-kania/fde-sandbox/pull/4), commit `fa05230575f571cfb433db01498969de4cac2b5b`; the merge established the deployment decision and `docs/runbook.md` recovery procedure, and retained the CI `lint-and-test` quality gate. | Closed 2026-12-22 |
| I4 | Security Trust Boundaries | Medium / 1 day | Production data, identities, secrets, and CI/CD have explicit least-privilege boundaries with no static keys. | Closed by merge PR [#5](https://github.com/greg-kania/fde-sandbox/pull/5), commit `e02c8021c4c827b724460907cc12b017366fbebd`; `docs/security_architecture.md` and the passwordless OIDC decision in `docs/decisions.md` passed the CI `lint-and-test` quality gate. | Closed 2026-12-23 |
| I5 | AI-Assisted Triage & Scaling Readiness | High / Multi-day | Quarantine triage is bounded by threat controls, and growth decisions have explicit RPO/RTO and anti-over-engineering thresholds. | Closed by merge PR [#6](https://github.com/greg-kania/fde-sandbox/pull/6), commit `c855f018a95116a47f5f991283993792fd1bf065`, and PR [#7](https://github.com/greg-kania/fde-sandbox/pull/7), commit `678ebfaf8647467698ae6ac996bf6e4d673d5efe`; `docs/ai_threat_model.md` and `docs/reliability_and_scaling.md` were accepted by the CI `lint-and-test` check, with no Python behavior added. | Closed 2026-12-27 |
| I6 | Post-Release Feedback Loop | High / Multi-sprint | Convert measured production feedback into one prioritized, validated v1 improvement and deliver it without expanding into Kafka, distributed processing, or autonomous data writes. | Open: no PR or release yet. Entry gate is an observed feedback item recorded as `feedback → backlog → PRD → initiative → release`; closure requires an approved PR, exact regression/evidence check, release notes, and verification against `SC-1` through `SC-3`. | Open 2026-12-28 |

## Delivery Sequence

The completed sequence is I0 → I1 → I2 → I3 → I4 → I5:

1. Establish a merge-quality CI gate.
2. Build and prove the walking-skeleton pipeline.
3. Make runs observable.
4. Define production operations and recovery.
5. Establish runtime and deployment security boundaries.
6. Harden for AI-assisted triage and future scale.

Post-release work is intentionally outside that closed sequence. I6 follows
`feedback → backlog → PRD → initiative → release`: production feedback becomes
backlog evidence, a scoped PRD defines the target, the initiative adds its
single outcome and acceptance evidence, and only the reviewed release closes
it.
