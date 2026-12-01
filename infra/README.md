# Infrastructure

The Bicep template creates a synthetic demo environment in one resource group:

- Linux Standard App Service plan with deployment slots;
- external agent Web App plus staging slot;
- evaluator Web App;
- user-assigned managed identity;
- Azure AI Search with Microsoft Entra authentication and local auth disabled;
- Foundry/AI Services account and project;
- Log Analytics and Application Insights;
- optional model deployments;
- least-privilege identity role assignments.

The deployment is parameterized. Run through `azd up`, not by placing real subscription, tenant, endpoint, or resource IDs in this repository.

## Caveat

Model availability changes. If a requested model version is unavailable in the selected region, rerun with another verified catalog version or set `deployModels=false` and deploy a supported model separately. Evaluation and cloud red-team features may be region constrained.

## Teardown

```bash
az group delete --name <resource-group> --yes --no-wait
```
