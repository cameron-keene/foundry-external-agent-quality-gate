# Platform decisions

## Verified contracts

- Microsoft Learn documents the AI Red Teaming Agent as a PyRIT-based model/agent service. Cloud agentic categories are preview and available only in supported regions.
- Current documentation says cloud AI Red Teaming supports Foundry-hosted prompt/container agents, but does **not** support non-Foundry agents. This sample therefore attacks an external endpoint through a local PyRIT-compatible callback runner. A hosted mirror is optional if cloud agentic risk categories are required.
- The Microsoft `ai-agent-evals` GitHub Action directly targets Foundry agents. External applications use the repository's HTTP target runner, then register/import compatible evaluator results through Foundry where the current API supports it.
- Azure Login and the Foundry evaluation extensions use OIDC. No client secret is checked in.

## Region and project choice

`eastus2` remains a useful default for organizations that use Foundry cloud red teaming. The validation deployment used `westus3` because the target subscription had zero App Service S1/P0v3 quota in `eastus2`. The infrastructure remains region-parameterized, so adopters should choose a region from the current evaluation/red-team/model catalog intersection and their own quota.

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
3. The source can be adapted to any existing agent, but this repository does not embed or infer private implementation details from an adopter's deployment.
4. Baseline, Balanced, and Quality router modes use the identical synthetic suite for comparability. Wellness-specific scores are reported as a category; a Quality-only subset is not presented as an overall route comparison.
