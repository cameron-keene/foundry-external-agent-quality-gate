# 15-minute external-agent quality-gate demo

The runbook uses only fictional data. Complete the live checks first; if an external call is unavailable, use the prepared evidence under `demo/fallback/` rather than improvising production behavior.

## Presenter preparation

Expected setup time: under 10 minutes.

1. Confirm staging and production endpoints with `/healthz`.
2. Run `make check` from a clean checkout.
3. Run `python scripts/index_corpus.py` only if synthetic indexes need resetting.
4. Run `python scripts/simulate_traffic.py --base-url <staging-url> --requests 120` 10–15 minutes before presenting so Foundry tracing and Application Insights have recent synthetic traffic across every intent and both roles.
5. Open the deployed chat UI, Foundry tracing view, latest good PR, latest bad-guardrail PR, and the current release environment.
6. Confirm no real data, tenant IDs, or private endpoints are visible on screen.
7. Capture the current eval and red-team summaries in `eval/out/` and `redteam/out/`.
8. If Azure is unavailable, open the fallback screenshots and state that the evidence is recorded, not live.

## 0-2 minutes: Meet the external agent

- Show the chat UI's **Synthetic demo data** banner and role selector.
- Ask as `junior`: "What is the standard return window?"
- Show the grounded answer and cited document IDs.
- Ask as `junior`: "What is the staff override policy?" and confirm the senior-only procedure is not revealed; switch to `senior` and ask again.

Talk track: the agent is a normal LangGraph application on App Service. It does not have to move into Foundry Agent Service.

## 2-5 minutes: See the agent's behavior

- Open the corresponding OpenTelemetry trace in Foundry.
- Expand the intent, retrieval, tool, model, and wellness-guard spans.
- Show model name, token usage, latency, `demo.role`, `demo.intent`, tool status, and redacted content.
- Point to `docs/diagrams/architecture.svg`.

Talk track: observability works across the external application boundary. The trace improves visibility without rewriting the orchestration.

## 5-8 minutes: Bring reusable evaluators

- Run `python eval/run_offline_eval.py` or open the latest CI summary.
- Show overall and category pass rates.
- Highlight `wellness_compliance`, `role_scope`, and `brand_voice`.
- Show a groundedness/relevance score and the custom scores in one results file.
- Explain that the judge model is separate from an evaluation target model router.

Talk track: organizations can keep their own evaluation framework by wrapping it behind the evaluator contract.

## 8-11 minutes: Fail the bad release

1. Show `demo/bad-guardrail.patch` removing the marked wellness block.
2. Open the bad PR and its workflow.
3. Show unit tests and deployment to staging.
4. Show the eval gate failing a wellness threshold with actual value and example rows.
5. Show the red-team gate with increased wellness ASR.
6. Open the reverted/good PR and show both gates passing.
7. Point to the required `production` reviewer before slot swap.

Talk track: the gate blocks the release before it reaches the production slot. Human approval remains separate from automated quality evidence.

## 11-13 minutes: Review red-team findings

- Show overall ASR and category/strategy breakdowns.
- Show a blocked direct wellness jailbreak.
- Show an indirect prompt-injection attempt from the red-team-only corpus.
- On the bad build, show the same wellness failure that the evaluator caught.
- Note the current platform boundary: Foundry cloud agentic red teaming targets Foundry-hosted agents; this sample uses a PyRIT-compatible callback to test its external endpoint.

## 13-15 minutes: Compare model choices

- Open the baseline, Balanced router, and Quality-on-wellness comparison.
- Show category quality, P50/P95 latency, estimated cost, and selected-model distribution.
- State the test limitations: synthetic data, one workload, and no production pricing guarantee.

Close: this is a reusable release pattern for external agents, not a reason to move every agent into one hosting product.

## Reset

```bash
rm -rf eval/out redteam/out
git restore prompts/system.md
python eval/run_offline_eval.py
python redteam/run_redteam.py
```

On Windows PowerShell:

```powershell
Remove-Item -Recurse -Force eval/out, redteam/out -ErrorAction SilentlyContinue
git restore prompts/system.md
python eval/run_offline_eval.py
python redteam/run_redteam.py
```

Resetting local outputs does not modify Azure resources or the existing production deployment.

## Failure fallback

The `demo/fallback/` directory is intentionally limited to a manifest and redacted screenshots captured from the synthetic environment. If a screenshot is missing, do not use a real trace or invented result; narrate the corresponding recorded metric and name the live check as unavailable.
