# Platform decisions

## Verified contracts

- Microsoft Learn documents the AI Red Teaming Agent as a PyRIT-based model/agent service. Cloud agentic categories are preview and available only in supported regions.
- Current documentation says cloud AI Red Teaming supports Foundry-hosted prompt/container agents, but does **not** support non-Foundry agents. This sample therefore attacks an external endpoint through a local PyRIT-compatible callback runner. A hosted mirror is optional if cloud agentic risk categories are required.
- The Microsoft `ai-agent-evals` GitHub Action directly targets Foundry agents. External applications use the repository's HTTP target runner, then register/import compatible evaluator results through Foundry where the current API supports it.
- Azure Login and the Foundry evaluation extensions use OIDC. No client secret is checked in.

## Region and project choice

`eastus2` is the initial demo candidate because both the current MCAPS demo resource and supported cloud red-teaming availability are centered there. Final deployment checks quota and the model catalog at `azd up` time; the infrastructure remains region-parameterized.

The checked-in template provisions an isolated resource group. Reusing an existing internal Foundry project is a deployment-time convenience, not a repository requirement.

## Preview features

- Foundry external observability/evaluation integration.
- AI Red Teaming Agent and agentic risk categories.
- Model router where selected.
- Any `azd ai agent`/`azd ai eval` extension command used by the workflow.

## External evaluator mechanism

The custom evaluator service exposes an HTTP API. The offline gate calls it directly. A code-based Foundry wrapper is included only where required by the deployed Foundry SDK/API because evaluator hosting mechanisms are preview and can change.

## Deviations from the source specification

1. The repository is intentionally generic and public-ready; customer-specific names and deployment details are excluded.
2. The external agent cannot be cloud-red-teamed as a non-Foundry agent with the current service. The equivalent local external-endpoint scan is mandatory; the hosted cloud scan is an optional cross-check.
3. The source can be adapted to any existing agent, but this repository does not embed or infer private Sage implementation details.
