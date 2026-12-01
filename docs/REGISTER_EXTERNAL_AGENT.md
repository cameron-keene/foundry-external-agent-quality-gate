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

## 3. Register the external endpoint

Use the currently supported Foundry **external agent** registration experience in the portal. Set:

- display name to a generic sample name;
- endpoint to the staging or production `/chat` route;
- authentication mode to Microsoft Entra or the network policy appropriate to the demo;
- health endpoint to `/healthz`;
- ownership and environment tags to `demo` and `synthetic`.

If the portal flow or API name changes, record the verified equivalent in `docs/DECISIONS.md`.

## 4. Evaluate

This sample's PR gate calls the external `/chat` endpoint directly and runs the configured custom and deterministic evaluators. Register the same evaluator definitions in Foundry where supported so external-endpoint rows can be stored alongside Foundry-native evaluation history.

## 5. Cloud red-team limitation

As of the verification date in `docs/DECISIONS.md`, cloud agentic AI red teaming supports Foundry-hosted agents and does not support non-Foundry agents. The mandatory release gate therefore runs PyRIT-compatible attacks through the external `/chat` callback. An optional Foundry-hosted mirror can be used for the cloud agentic scorecard, but it must not be presented as testing the external runtime itself.
