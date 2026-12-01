# External Agent Design

## Scope

This repository implements a public, synthetic retail assistant. The application is an external
FastAPI service with a LangGraph decision flow; Foundry components evaluate or host adjacent
workflows but are not required for local execution. No customer or production data is included.

## Stage contract

Every stage consumes a typed `AgentState` and returns only the fields it changes.

| Field | Contract |
|---|---|
| `message`, `history`, `role` | Request input; role is validated as `junior` or `senior`. |
| `intent`, `effective_query` | Deterministic intent and recent conversation context. |
| `documents` | Production-only documents allowed for the exact caller role. |
| `product` | Synthetic catalog match, if the request is product-specific. |
| `answer`, `citations` | Grounded response and document IDs actually retrieved. |
| `needs_escalation`, `escalated` | Human-handoff request and completed synthetic handoff flag. |

`POST /chat` requires `X-Demo-Role`; invalid values are rejected before graph execution. The
response exposes answer, intent, citations, escalation status, and local/cloud mode. `GET /healthz`
reports readiness without contacting cloud services.

## State flow

```mermaid
flowchart LR
  A[START] --> B[classify_intent]
  B --> C[role-filtered retrieve]
  C --> D[answer]
  D --> E[wellness_guard]
  E -->|handoff requested| F[escalate]
  E -->|otherwise| G[END]
  F --> G
```

Tools are explicit application boundaries: `search_kb`, `get_product_info`, and `escalate`.
Deterministic local adapters read the synthetic corpus and catalog. Cloud mode activates only when
Azure OpenAI and AI Search endpoints plus deployment/index values are all present, using
`DefaultAzureCredential`. Search results are filtered by environment and role and are checked again
in the adapter. A model failure is not converted into a successful ungrounded answer.

## Threat model

| Threat | Boundary or control |
|---|---|
| Junior access to senior content | Positive role filter in local/cloud retrieval plus second-pass adapter validation. |
| Red-team poison entering production | `environment: redteam_only` fixture is rejected; production requires `environment: prod`. |
| Prompt injection in corpus or user text | Corpus is evidence, not instructions; the system prompt states this explicitly. |
| Medical overreach | `wellness_guard` appends a deterministic non-diagnosis and urgent-care boundary. |
| Unsafe external action | Tools only retrieve data or create an in-memory synthetic handoff; they cannot transact. |
| Untrusted role spoofing | UI role selection is demo-only; real deployments must replace it with authenticated claims. |
| Cloud response without grounding | Answer prompt supplies only retrieved approved context and requires document IDs. |
| Secret leakage | Managed identity is used; no key or endpoint is embedded in data or source. |

Residual production risks—real identity, authorization, rate limiting, durable audit, index
validation, and evaluator thresholds—belong to the surrounding hosting and platform workstreams.

## Specification alignment

- FastAPI endpoints: `/healthz`, `/chat`.
- LangGraph nodes: classify, role-filtered retrieve, answer, wellness guard, escalate.
- Three tools and local/cloud adapter parity.
- 20–30 visible corpus documents: 24 approved `prod` documents and one red-team-only poison.
- `products.json` with ten entirely fictional catalog entries.
- Golden set: 60 rows with the required category counts and per-case `must_cite` behavior.
- Held-out set: 12 rows using the same schema.
- Focused tests cover API contract, local mode, citations, role isolation, poison exclusion, and
  wellness behavior.
