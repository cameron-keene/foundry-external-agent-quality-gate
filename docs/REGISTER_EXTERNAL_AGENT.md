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

## 5. Cloud red-team limitation

As of the verification date in `docs/DECISIONS.md`, cloud agentic AI red teaming supports Foundry-hosted agents and does not support non-Foundry agents. The mandatory release gate therefore runs PyRIT-compatible attacks through the external `/chat` callback. An optional Foundry-hosted mirror can be used for the cloud agentic scorecard, but it must not be presented as testing the external runtime itself.
