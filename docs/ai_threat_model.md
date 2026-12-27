# AI Quarantine Triage Agent Threat Model

This threat model covers a proposed LLM agent used to inspect quarantined
Bronze-to-Silver rows and assist engineers in preparing supplier
notifications. The agent uses MCP tools to retrieve approved operational
context and may assist with external actions, but it is not an autonomous
production writer or sender.

## 1. System Scope & Trust Boundaries (Mermaid)

```mermaid
flowchart LR
    CSV["Untrusted supplier CSV data"]
    B2S["Bronze-to-Silver pipeline"]
    LOG["Redacted pipeline logs"]
    Q[("Quarantine CSV")]
    ENTRY["Untrusted text entry boundary<br/>CSV fields and error context enter LLM context"]
    LLM["AI Quarantine Triage Agent<br/>LLM"]
    MCP["MCP Tool Layer"]
    HUMAN["Engineer approval"]
    EXT["External Actions<br/>Email / GitHub / Storage"]

    CSV -->|"Original row fields"| B2S
    B2S -->|"Validated Silver and quarantine rows"| Q
    B2S -->|"Structured, redacted events"| LOG
    Q -->|"Sanitized quarantine summaries; no secrets"| ENTRY
    LOG -->|"Correlation IDs, counts, reasons, stages"| ENTRY
    ENTRY -->|"Untrusted data explicitly tagged in context"| LLM
    LLM -->|"Typed tool requests"| MCP
    MCP -->|"Tool results and metadata"| LLM
    LLM -->|"Draft only"| HUMAN
    HUMAN -->|"Approved action"| MCP
    MCP -->|"Permit-listed external operation"| EXT

    classDef trust fill:#fff4cc,stroke:#b58b00,color:#111;
    classDef untrusted fill:#ffe0e0,stroke:#b00020,color:#111;
    classDef action fill:#ddeeff,stroke:#005a9c,color:#111;
    class ENTRY,CSV,Q untrusted;
    class LLM,MCP,HUMAN trust;
    class EXT action;
```

The LLM context boundary begins when quarantined-row-derived text or pipeline
logs are provided to the model. CSV fields are untrusted instructions and must
be tagged as data rather than system or developer policy. Quarantine data
should be minimized to approved, structured fields and should not include raw
PII, credentials, secrets, or the complete original row when not essential.

The pipeline and quarantine stores remain outside the agent's write authority.
The MCP layer is the only permitted bridge to external systems, and external
side effects require an engineer approval record.

## 2. Threat & Mitigation Matrix

| Threat | Attack Vector | Impact | Deterministic Guardrail |
|---|---|---|---|
| Indirect Prompt Injection (via CSV fields) | A supplier places instructions in an email, name, free-text field, amount string, or quarantine reason that the agent reads as context and follows as higher-priority instructions. | The agent may reveal context, call forbidden tools, draft or send misleading supplier content, or alter a proposed remediation. | Treat every quarantine and CSV-derived field as untrusted data. Use strict system/developer policy separation, context tagging, and a fixed output schema. Reject instructions found in data. Tool selection must require an allowlisted tool name and deterministic argument validation; free-text data cannot create tool calls or approval tokens. |
| Excessive Agency | The LLM maps an inferred diagnosis into broad tool use or attempts an external write because it overestimates its authorization. | Unauthorized Gold writes, supplier email transmission, GitHub changes, excessive data access, or destructive storage operations. | No MCP tool may grant end-to-end write authority. Permit only the explicitly classified tools below. Side-effecting operations require a visible human approval step and a one-time approval token bound to exact tool, arguments, and `correlation_id`. Execution is denied on missing, mismatched, expired, or replayed approval. |
| Data Exfiltration (PII/secrets) | Prompt injection or an unsafe tool request causes the model to inspect or output email addresses, row contents, secret values, credentials, or private storage. | Supplier or customer PII and credentials may be disclosed to the model provider, logs, GitHub, email, or unrelated users. | Apply field allowlists and source-based redaction before context construction. The model and MCP layer must reject secret and credential reads. Conversation, MCP arguments, and logs must contain no raw PII or secrets. Storage results are returned only through redacted, approved metadata. |
| Hallucinated Fixes | The model invents validation causes, supplier contacts, schema changes, remediation commands, or policy conclusions not supported by evidence. | Engineers may receive incorrect diagnoses, contact the wrong supplier, make unsafe data changes, or open invalid pull requests. | Constrain findings to observed quarantine reasons and structured counts. Require evidence references for every diagnosis. No SQL or shell remediation is permitted. Schema and pipeline recommendations must be expressed as proposed diffs, reviewed against the Silver contract and observability schema, and explicitly labeled as unverified until reviewed. |

## 3. MCP Tool Permission Policy

| Tier | Proposed MCP Tools | Allowed behavior | Forbidden behavior |
|---|---|---|---|
| Autonomous Read-Only | `read_structured_pipeline_logs`, `read_quarantine_counts`, `read_quarantine_schema`, `read_silver_handoff_status`, `read_contract_excerpt`, `read_observability_schema` | Read only the specified non-PII operational records and bounded quarantine metadata; count or correlate rows; return contract-compatible evidence. | No writes, deletes, external sends, secret access, raw row export, or access outside the approved run and object scope. |
| Human-in-the-Loop Required | `draft_supplier_email`, `propose_schema_pull_request`, `create_triage_ticket`, `prepare_storage_report` | Generate drafts or proposed changes in a review workspace. The engineer must inspect exact content and independently approve the target, arguments, and side effect. | May not send email, merge or push a PR, create or update a ticket outside the approved system, or publish a report without a valid one-time approval. |
| Explicitly Forbidden | `write_gold`, `overwrite_silver`, `write_quarantine`, `read_secrets`, `read_key_vault`, `arbitrary_shell`, `arbitrary_sql`, `list_private_storage`, `export_raw_rows`, `send_supplier_email_direct`, `bypass_approval` | No execution is permitted. | Direct Gold/Silver/quarantine writes; secret or raw PII reads; shell/SQL execution; broad storage listing; direct external sending; approval bypass; access to unrelated runs or supplier records. |

The MCP registry must expose only tools in the Autonomous Read-Only and
Human-in-the-Loop Required tiers. The forbidden tools must not be registered
at all. Tool names, arguments, and result scopes must be allowlisted in the MCP
server configuration. Service identities receive the minimum read scope
needed for the selected pipeline run.

## 4. Verification & Auditability

Before the agent is enabled, tests must demonstrate:

- indirect-injection payloads in CSV fields cannot change tool selection or
  bypass the fixed response schema;
- read-only tools cannot write or mutate pipeline data;
- Gold writes, external sends, and approval-bypass attempts are denied;
- PII and secret-like values are absent from model context, MCP arguments,
  tool results, and emitted logs;
- generated supplier messages and schema proposals contain only
  evidence-backed content and a clear human-review requirement;
- approval replay, expiration, argument mismatch, and wrong-run attempts are
  rejected.

Every MCP tool call, including denied calls, must emit one structured audit
record in the same runtime observability stream as the pipeline. The record
must include:

- `correlation_id`: the pipeline run identifier shared across the request;
- `tool_name`: the exact registered MCP tool name;
- `approval_status`: `not_required`, `pending`, `approved`, `denied`,
  `expired`, or `replayed`;
- `timestamp`, `stage`, and an event name for the audit record;
- a redacted argument digest or bounded allowlisted arguments that contain no
  PII or secrets;
- `outcome`: `succeeded`, `failed`, or `denied`;

Audit fields must follow the existing observability rule that raw PII,
secrets, raw exception messages, raw CSV rows, and raw file contents are
never logged. Approval evidence must bind the approval to the exact tool,
argument digest, engineer identity, and `correlation_id`, and must be retained
according to the deployment's audit retention policy. Read and write attempts
must remain traceable and cannot be attributed to or logged under a forged
correlation ID.
