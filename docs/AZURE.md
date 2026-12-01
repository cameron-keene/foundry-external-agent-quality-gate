# Azure setup and operations

## Prerequisites

- Azure subscription with permission to create a resource group, App Service, AI Search, AI Services/Foundry, Log Analytics, Application Insights, managed identities, and role assignments.
- Azure CLI, Bicep, `azd`, and the Foundry CLI extensions.
- Model quota in a selected region.

## Provision

1. Create a repository-scoped `azd` environment.
2. Run `azd auth login`.
3. Select the region. `eastus2` is the initial candidate because the sample's observability, evaluation, and optional cloud red-team checks intersect there.
4. Run `azd up`.
5. Run the corpus indexer through the post-provision hook or directly after setting the generated environment values.

The deployment uses managed identity and disables Search local authentication. The signed-in deployer receives only the Search contributor role needed by the indexer.

## GitHub OIDC

Create a user-assigned managed identity or Entra application with:

- Foundry User on the Foundry project;
- Search Index Data Contributor/Reader as needed for the exact workflow;
- Contributor only on the dedicated demo resource group for deployment reconciliation;
- a federated credential whose subject exactly matches the repository/workflow/environment claim.

Never copy a subject or identifier from another repository. Store client, tenant, and subscription IDs as GitHub environment/repository secrets and non-sensitive resource names as environment variables.

## Staging and release

Pull requests deploy to the App Service staging slot, smoke test it, evaluate it, and red-team it. The production release workflow runs the same live checks and requires the protected `production` environment's manual approval before slot swap.

The staging slot is explicitly a synthetic demo environment and can opt in to the `X-Demo-Role` toggle. The production slot disables that header path. It rejects chat requests until the deployer enables App Service/Entra authentication and explicitly sets `TRUST_APP_SERVICE_CLAIMS=true`; roles then come from validated App Service `Demo.Senior` claims, not the request header. Never enable the demo-role toggle on an app containing real data.

## Cost controls

- The Bicep default uses one Standard S1 plan, the lowest slot-capable tier used by the sample.
- Limit PR evaluation to a deterministic subset; run the full dataset nightly.
- Keep red-team strategies in a small CI profile and the complete set in nightly runs.
- Record actual model tokens and estimated cost per run.
- Delete the dedicated resource group when the demo is no longer needed.

## Teardown

```bash
az group delete --name <resource-group> --yes --no-wait
```

Deleting a resource group is destructive. Confirm the group is dedicated to this sample before running the command.
