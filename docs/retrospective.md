# E2E Delivery Retrospective

## 1. Delivery Summary

Initiatives 0–5 delivered a verified walking-skeleton supplier-data product:

- **I0 — CI quality gate:** GitHub Actions added Ruff and `pytest -v` on pushes
  and pull requests to `main`.
- **I1 — Walking skeleton:** Bronze→Silver→Gold processing was implemented
  with exact quarantine behavior and a Silver-to-Gold contract.
- **I2 — Observability:** Structured JSON lifecycle events and
  `correlation_id` tracing were added and tested.
- **I3 — Operations:** The deployment and recovery runbook, manual fallback,
  and bounded safe-retry procedure were documented.
- **I4 — Security:** GCP trust boundaries and passwordless OIDC/least-privilege
  design were established.
- **I5 — Readiness:** AI quarantine triage and 10x scaling risks were modeled
  without adding implementation; RPO/RTO and anti-over-engineering guardrails
  were recorded.

PRs #1–#7 closed these initiatives with test or review evidence. The current
repository verification is `ruff check .` plus `pytest -v` with 13 passing
tests. The retrospective below distills 14 delivery lessons.

## 2. What Went Well

1. **Specs before code:** the Silver-to-Gold contract and observability schema
   were established before their respective implementations.
2. **Automated pre-commit review:** local Ruff and pytest use prevented avoidable
   drift, while GitHub Actions made the same quality gate visible to every PR.
3. **A small CI gate on Day 1:** PR #1 created a repeatable merge requirement
   before feature work accelerated.
4. **Boundary contracts:** exact rows, quarantine reasons, Gold calculations,
   and error behavior became testable acceptance criteria.
5. **Walking-skeleton sequencing:** I0–I1 proved one complete batch and merge
   path before observability, operations, and threat modeling expanded scope.
6. **Structured JSON observability:** a shared `correlation_id` gave an auditable
   run trace while excluding raw PII and secrets from logs.
7. **Passwordless OIDC design:** CI and runtime identities, repository/branch
   scope, short-lived credentials, and forbidden IAM roles were explicit.
8. **Honest scope control:** real-time dashboards, streaming infrastructure,
   autonomous LLM writes, and distributed processing were deliberately rejected
   from v1.
9. **Pragmatic recovery:** the runbook separated no-transaction writes, safe
   retries, and manual fallback instead of presenting failed runs as
   automatically recoverable.
10. **Evidence-based closure:** each initiative was tied to merged PR/check
    evidence rather than simply saying code was written.

## 3. What Went Wrong & Friction Encountered

11. **Git/GitHub Desktop auth confusion:** multiple GitHub accounts and clients
    sometimes made ownership, push identity, and branch publishing unclear.
    Re-authentication and account verification added avoidable handoff risk.
12. **A PR merged while CI was pending:** merge timing moved ahead of complete
    quality-gate evidence and required additional confidence from the resulting
    commit rather than a clean, finished PR check.
13. **Early `__pycache__` hygiene:** bytecode/cache directories appeared during
    work and had to be separated from source changes; the repository needed
    stronger ignore discipline and cleaner status checks before committing.
14. **Spec/code alignment:** contract, observability, and deployment wording
    evolved at different times and depths. Azure wording later needed to be
    reconciled with the GCP/Cloud Run target, and product/initiative artifacts
    needed exact branch recovery before handover. Architecture also remained
    ahead of live wiring: branch protection, GCS bindings, deployment, and
    production evidence are still open, so design and local behavior must not
    be reported as a deployed production system.

The result was a secure-by-design, tested walking skeleton, not a claim that
it was already operating in a live GCP production environment.

## 4. Actionable Playbook Rules for Next Project (Practical Exercise)

1. **Day 1 identity check:** before the first commit, verify the active GitHub
   account, Git author, SSH/HTTPS credential, target organization, and branch
   protection owner. Record the identity used for every PR.

2. **Day 1 green gate:** add Ruff/lint and the smallest test command to CI
   before feature code. Set branch protection to require those checks and do
   not merge while CI is pending or stale.

3. **Day 1 repository hygiene:** create the ignore file, Python cache policy,
   and artifact cleanup rule first. Run `git status --short` immediately
   before every commit and remove generated files from the diff.

4. **Spec-contract-first loop:** write one executable contract per outcome,
   implement it, add exact acceptance tests, and only then expand scope.
   Keep contract, code, runbook, and decision documents tied to the same PR.

5. **Evidence-before-closure exercise:** for every initiative, record the PR,
   commit, exact test/CI check, and open/close date. Add a red/amber/green
   review of live wiring, secrets, IAM, and branch protection; never label a
   designed deployment as deployed.
