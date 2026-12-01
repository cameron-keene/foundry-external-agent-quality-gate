# External Agent Quality Gate

Reference implementation for evaluating an externally hosted LangGraph agent with Microsoft Foundry before release. The sample demonstrates:

- an external FastAPI + LangGraph retail store assistant;
- role-filtered retrieval over synthetic content;
- OpenTelemetry traces that can be connected to Application Insights and Foundry;
- reusable custom evaluators for wellness compliance, role scope, and brand voice;
- evaluation and red-team gates that fail a release on policy regressions;
- App Service staging-slot deployment and manual production approval;
- a baseline versus model-router comparison.

All sample data is fictional. The repository does not contain customer content or production credentials.

## Demo story

The agent remains a normal external application. It does not need to move into Foundry Agent Service to be observed and evaluated. A bad pull request removes a wellness guardrail, the category-specific evaluator detects the regression, red-team attack success rises, and CI blocks the release.

## Quick start

Requirements: Python 3.11+, `make`, and either Azure CLI login for Azure mode or no cloud credentials for deterministic local mode.

```bash
python -m venv .venv
source .venv/bin/activate  # PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
make dev
```

Open `http://localhost:8000`.

Run the local checks:

```bash
make test
make eval
make redteam
make score
```

The offline runners work deterministically without Azure credentials. Azure mode is enabled through the values documented in `.env.example`.

## Azure deployment

```bash
azd auth login
azd up
```

The template provisions an App Service with a staging slot, Azure AI Search, Application Insights, Log Analytics, and the Foundry project inputs used by the observability/evaluation workflows. See `docs/AZURE.md` for region support, RBAC, OIDC, deployment, and teardown.

## Repository map

| Path | Purpose |
|---|---|
| `app/` | External FastAPI + LangGraph assistant |
| `web/` | Role-selectable demo chat UI |
| `data/` | Synthetic corpus, products, golden and held-out sets |
| `evaluators/` | Reusable custom quality evaluators |
| `eval/` | Offline eval, gate, and model-router comparison |
| `redteam/` | External-endpoint attack objectives, runner, and ASR gate |
| `infra/` | Bicep and `azd` deployment |
| `.github/workflows/` | CI, release, and nightly quality gates |
| `demo/` | Bad-build patch and presenter runbook |
| `docs/` | Architecture, platform decisions, and external-agent registration |

## Safety model

The agent can search and answer. It cannot publish, approve, send, pay, diagnose, prescribe, or expose content outside the caller's role. Human review remains the production boundary.

## Contributing

See `CONTRIBUTING.md`. Use synthetic data only and never commit credentials, customer data, tenant-specific endpoints, or deployment outputs.
