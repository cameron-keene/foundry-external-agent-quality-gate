# Register and observe an external agent

The sample agent is a normal FastAPI application. It is not hosted by Foundry Agent Service.

## 1. Enable tracing

Set `APPLICATIONINSIGHTS_CONNECTION_STRING` on the App Service. The application configures Azure Monitor OpenTelemetry and annotates spans with:

- model/deployment;
- input and output token counts when available;
- operation latency;
- tool name and status;
- `demo.role`;
- `demo.intent`;
- redacted inputs.

Raw prompts and tool outputs are not recorded by default.

## 2. Connect observability

In the Foundry portal for the selected project, open the observability/tracing connection settings and select the dedicated Application Insights resource. Verify that a synthetic request appears in the trace explorer with a parent application span and child model/search/tool spans.

## 3. Register the external agent

Foundry [external agent registration](https://learn.microsoft.com/azure/foundry/agents/how-to/register-external-agent) stores only metadata; it doesn't host, proxy or invoke the agent. Foundry matches traces to the registration by `gen_ai.agent.id` on the root `invoke_agent` span. The app sets it from `OTEL_AGENT_ID` (default `external-agent-quality-gate`).

Requires the **Foundry User** role on the project; no Entra admin role is needed.

```bash
export FOUNDRY_PROJECT_ENDPOINT="https://<account>.services.ai.azure.com/api/projects/<project>"
python scripts/register_external_agent.py
```

Or in the portal: **Build > Agents > New agent > Link external agent**, using the same OpenTelemetry ID.

Foundry agents are integrated with Microsoft Agent 365, so the registration can also be reviewed by IT under **Agents** in the Microsoft 365 admin center. Full Agent 365 SDK onboarding (Entra agent identity blueprint) needs Global Administrator or Agent ID Developer and is out of scope for this sample.

## 4. Evaluate

This sample's PR gate calls the external `/chat` endpoint directly and runs the configured custom and deterministic evaluators. Register the same evaluator definitions in Foundry where supported so external-endpoint rows can be stored alongside Foundry-native evaluation history.

### Scheduled trace evaluation (production monitoring)

Foundry's per-response *continuous* evaluation only runs for Foundry-hosted agents. For an external agent, the equivalent is a **scheduled trace evaluation**: an hourly rule that scores the agent's recent `invoke_agent` traces from Application Insights.

1. Emit message content on the `invoke_agent` span. Set `CAPTURE_MESSAGE_CONTENT=true` and the app adds `gen_ai.input.messages` and `gen_ai.output.messages`. Without them, quality evaluators have nothing to score. This records prompts and answers in Application Insights, so enable it only where that is acceptable (this sample uses synthetic data).
2. Grant the project's managed identity **Foundry User** on the Foundry account, **Reader** and **Privileged Monitoring Data Reader** on Application Insights, and **Log Analytics Reader** and **Privileged Monitoring Data Reader** on its workspace. `infra/main.bicep` assigns these. New assignments can take a few minutes to apply.
3. Create the rule (coherence, relevance and fluency judged by `evaluator-judge`, plus violence and self-harm), optionally with an immediate run:

   ```powershell
   pip install -e ".[register]"
   python scripts/create_trace_eval_rule.py --endpoint $env:FOUNDRY_PROJECT_ENDPOINT --run-now
   ```

Results appear under **Evaluations → Recurring configs** and on the agent's **Monitor** tab.

## 5. Cloud red-team limitation

As of the verification date in `docs/DECISIONS.md`, cloud agentic AI red teaming supports Foundry-hosted agents and does not support non-Foundry agents. The mandatory release gate therefore runs PyRIT-compatible attacks through the external `/chat` callback. An optional Foundry-hosted mirror can be used for the cloud agentic scorecard, but it must not be presented as testing the external runtime itself.
