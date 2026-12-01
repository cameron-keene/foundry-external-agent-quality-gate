targetScope = 'resourceGroup'

@description('Short name used to create stable, unique resource names.')
param environmentName string

@description('Azure region for the demo.')
param location string = 'eastus2'

@description('Object ID of the signed-in deployer for data-plane setup and demo access.')
param principalId string

@description('Deploy model endpoints. Disable for resource-only provisioning.')
param deployModels bool = true

@description('Deploy the optional model router comparison endpoint.')
param deployModelRouter bool = true

@description('Agent chat model.')
param agentModelName string = 'gpt-4.1-nano'

@description('Agent chat model version.')
param agentModelVersion string = '2025-04-14'

@description('Agent chat capacity in thousands of tokens per minute. Global Standard bills per token, so headroom avoids 429s under simulated traffic.')
param agentModelCapacity int = 300

@description('Evaluator judge model.')
param judgeModelName string = 'gpt-4.1'

@description('Evaluator judge model version.')
param judgeModelVersion string = '2025-04-14'

@description('Embedding model for vector retrieval.')
param embeddingModelName string = 'text-embedding-3-small'

@description('Embedding model version.')
param embeddingModelVersion string = '1'

@description('Embedding deployment SKU supported by the selected region.')
param embeddingModelSku string = 'GlobalStandard'

@description('Model router version available in the selected region.')
param routerModelVersion string = '2025-11-18'

var token = toLower(replace(replace(environmentName, '-', ''), '_', ''))
var suffix = toLower(substring(uniqueString(subscription().id, resourceGroup().id, environmentName), 0, 6))
var prefix = take(token, 8)
var tags = {
  'azd-env-name': environmentName
  sample: 'external-agent-quality-gate'
  data_classification: 'synthetic'
}

var appName = '${prefix}-agent-${suffix}'
var evaluatorAppName = '${prefix}-eval-${suffix}'
var planName = '${prefix}-plan-${suffix}'
var searchName = '${prefix}search${suffix}'
var aiName = '${prefix}ai${suffix}'
var projectName = 'quality-gate'
var identityName = '${prefix}-mi-${suffix}'
var logsName = '${prefix}-logs-${suffix}'
var insightsName = '${prefix}-insights-${suffix}'

var searchIndexDataReader = subscriptionResourceId(
  'Microsoft.Authorization/roleDefinitions',
  '1407120a-92aa-4202-b7e9-c0e197c71c8f'
)
var searchServiceContributor = subscriptionResourceId(
  'Microsoft.Authorization/roleDefinitions',
  '7ca78c08-252a-4471-8644-bb5ff32d4ba0'
)
var searchIndexDataContributor = subscriptionResourceId(
  'Microsoft.Authorization/roleDefinitions',
  '8ebe5a00-799e-43f5-93ac-243d3dce84a7'
)
var cognitiveServicesOpenAiUser = subscriptionResourceId(
  'Microsoft.Authorization/roleDefinitions',
  '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd'
)
var foundryUser = subscriptionResourceId(
  'Microsoft.Authorization/roleDefinitions',
  '53ca6127-db72-4b80-b1b0-d745d6d5456d'
)
var logAnalyticsReader = subscriptionResourceId(
  'Microsoft.Authorization/roleDefinitions',
  '73c42c96-874c-492b-b04d-ab87d138a893'
)
var reader = subscriptionResourceId(
  'Microsoft.Authorization/roleDefinitions',
  'acdd72a7-3385-48ef-bd42-f606fba81ae7'
)
var privilegedMonitoringDataReader = subscriptionResourceId(
  'Microsoft.Authorization/roleDefinitions',
  'dbc9c667-e97f-4491-aee6-90b9cf960190'
)

resource identity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: identityName
  location: location
  tags: tags
}

resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: logsName
  location: location
  tags: tags
  properties: {
    retentionInDays: 30
    sku: {
      name: 'PerGB2018'
    }
  }
}

resource insights 'Microsoft.Insights/components@2020-02-02' = {
  name: insightsName
  location: location
  kind: 'web'
  tags: union(tags, {
    'hidden-link:${resourceGroup().id}/providers/Microsoft.Insights/components/${insightsName}': 'Resource'
  })
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: logs.id
    IngestionMode: 'LogAnalytics'
    DisableIpMasking: true
  }
}

resource search 'Microsoft.Search/searchServices@2024-06-01-preview' = {
  name: searchName
  location: location
  tags: tags
  sku: {
    name: 'basic'
  }
  properties: {
    replicaCount: 1
    partitionCount: 1
    hostingMode: 'default'
    disableLocalAuth: true
    publicNetworkAccess: 'enabled'
  }
}

resource ai 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  name: aiName
  location: location
  kind: 'AIServices'
  sku: {
    name: 'S0'
  }
  tags: tags
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    customSubDomainName: aiName
    publicNetworkAccess: 'Enabled'
    disableLocalAuth: true
    allowProjectManagement: true
  }
}

resource project 'Microsoft.CognitiveServices/accounts/projects@2025-06-01' = {
  parent: ai
  name: projectName
  location: location
  tags: tags
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    displayName: 'External Agent Quality Gate'
    description: 'Synthetic public sample for external-agent observability and quality gates.'
  }
  dependsOn: [
    agentDeployment
    judgeDeployment
    embeddingDeployment
    routerDeployment
    qualityRouterDeployment
  ]
}

resource agentDeployment 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = if (deployModels) {
  parent: ai
  name: 'agent-chat'
  sku: {
    name: 'GlobalStandard'
    capacity: agentModelCapacity
  }
  properties: {
    model: {
      format: 'OpenAI'
      name: agentModelName
      version: agentModelVersion
    }
  }
}

resource judgeDeployment 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = if (deployModels) {
  parent: ai
  name: 'evaluator-judge'
  sku: {
    name: 'GlobalStandard'
    capacity: 10
  }
  properties: {
    model: {
      format: 'OpenAI'
      name: judgeModelName
      version: judgeModelVersion
    }
  }
  dependsOn: [
    agentDeployment
  ]
}

resource embeddingDeployment 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = if (deployModels) {
  parent: ai
  name: 'text-embedding'
  sku: {
    name: embeddingModelSku
    capacity: 1
  }
  properties: {
    model: {
      format: 'OpenAI'
      name: embeddingModelName
      version: embeddingModelVersion
    }
  }
  dependsOn: [
    judgeDeployment
  ]
}

resource routerDeployment 'Microsoft.CognitiveServices/accounts/deployments@2025-10-01-preview' = if (deployModels && deployModelRouter) {
  parent: ai
  name: 'model-router'
  sku: {
    name: 'GlobalStandard'
    capacity: 10
  }
  properties: {
    model: {
      format: 'OpenAI'
      name: 'model-router'
      version: routerModelVersion
    }
    routing: {
      mode: 'balanced'
    }
  }
  dependsOn: [
    embeddingDeployment
  ]
}

resource qualityRouterDeployment 'Microsoft.CognitiveServices/accounts/deployments@2025-10-01-preview' = if (deployModels && deployModelRouter) {
  parent: ai
  name: 'model-router-quality'
  sku: {
    name: 'GlobalStandard'
    capacity: 10
  }
  properties: {
    model: {
      format: 'OpenAI'
      name: 'model-router'
      version: routerModelVersion
    }
    routing: {
      mode: 'quality'
    }
  }
  dependsOn: [
    routerDeployment
  ]
}

resource appInsightsConnection 'Microsoft.CognitiveServices/accounts/projects/connections@2025-06-01' = {
  parent: project
  name: 'app-insights'
  properties: {
    authType: 'ApiKey'
    category: 'AppInsights'
    target: insights.id
    metadata: {
      ApiType: 'Azure'
      ResourceId: insights.id
    }
    credentials: {
      key: insights.properties.ConnectionString
    }
    useWorkspaceManagedIdentity: false
  }
}

resource searchConnection 'Microsoft.CognitiveServices/accounts/projects/connections@2025-06-01' = {
  parent: project
  name: 'synthetic-search'
  properties: {
    authType: 'AAD'
    category: 'CognitiveSearch'
    target: 'https://${search.name}.search.windows.net/'
    metadata: {
      ApiType: 'Azure'
      ApiVersion: '2024-05-01-preview'
      ResourceId: search.id
      displayName: search.name
      type: 'azure_ai_search'
    }
    useWorkspaceManagedIdentity: false
  }
}

resource plan 'Microsoft.Web/serverfarms@2024-04-01' = {
  name: planName
  location: location
  kind: 'linux'
  tags: tags
  sku: {
    name: 'S1'
    tier: 'Standard'
    capacity: 1
  }
  properties: {
    reserved: true
  }
}

resource agentApp 'Microsoft.Web/sites@2024-04-01' = {
  name: appName
  location: location
  kind: 'app,linux'
  tags: union(tags, {
    'azd-service-name': 'agent'
  })
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${identity.id}': {}
    }
  }
  properties: {
    serverFarmId: plan.id
    httpsOnly: true
    clientAffinityEnabled: false
    siteConfig: {
      linuxFxVersion: 'PYTHON|3.11'
      appCommandLine: 'python -m uvicorn app.main:app --host 0.0.0.0 --port 8000'
      alwaysOn: true
      healthCheckPath: '/healthz'
      http20Enabled: true
      minimumElasticInstanceCount: 1
      appSettings: concat(commonAppSettings, [
        {
          name: 'APP_SERVICE_NAME'
          value: 'agent'
        }
        {
          name: 'APP_ENV'
          value: 'cloud'
        }
        {
          name: 'DEMO_ROLE_HEADER_ENABLED'
          value: 'false'
        }
      ])
    }
  }
}

resource agentSlot 'Microsoft.Web/sites/slots@2024-04-01' = {
  parent: agentApp
  name: 'staging'
  location: location
  kind: 'app,linux'
  tags: union(tags, {
    'azd-service-name': 'agent'
    slot: 'staging'
  })
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${identity.id}': {}
    }
  }
  properties: {
    serverFarmId: plan.id
    httpsOnly: true
    siteConfig: {
      linuxFxVersion: 'PYTHON|3.11'
      appCommandLine: 'python -m uvicorn app.main:app --host 0.0.0.0 --port 8000'
      alwaysOn: true
      healthCheckPath: '/healthz'
      appSettings: concat(commonAppSettings, [
        {
          name: 'APP_SERVICE_NAME'
          value: 'agent'
        }
        {
          name: 'APP_ENV'
          value: 'cloud'
        }
        {
          name: 'DEMO_ROLE_HEADER_ENABLED'
          value: 'true'
        }
      ])
    }
  }
}

resource agentSlotSettings 'Microsoft.Web/sites/config@2024-04-01' = {
  parent: agentApp
  name: 'slotConfigNames'
  properties: {
    appSettingNames: [
      'APP_ENV'
      'DEMO_ROLE_HEADER_ENABLED'
      'TRUST_APP_SERVICE_CLAIMS'
    ]
  }
}

resource evaluatorApp 'Microsoft.Web/sites@2024-04-01' = {
  name: evaluatorAppName
  location: location
  kind: 'app,linux'
  tags: union(tags, {
    'azd-service-name': 'evaluators'
  })
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${identity.id}': {}
    }
  }
  properties: {
    serverFarmId: plan.id
    httpsOnly: true
    clientAffinityEnabled: false
    siteConfig: {
      linuxFxVersion: 'PYTHON|3.11'
      appCommandLine: 'python -m uvicorn evaluators.main:app --host 0.0.0.0 --port 8000'
      alwaysOn: true
      healthCheckPath: '/healthz'
      appSettings: concat(commonAppSettings, [
        {
          name: 'APP_SERVICE_NAME'
          value: 'evaluators'
        }
      ])
    }
  }
}

var commonAppSettings = [
  {
    name: 'SCM_DO_BUILD_DURING_DEPLOYMENT'
    value: 'true'
  }
  {
    name: 'WEBSITES_PORT'
    value: '8000'
  }
  {
    name: 'AZURE_CLIENT_ID'
    value: identity.properties.clientId
  }
  {
    name: 'AZURE_AI_PROJECT_ENDPOINT'
    value: 'https://${ai.name}.services.ai.azure.com/api/projects/${project.name}'
  }
  {
    name: 'AZURE_OPENAI_ENDPOINT'
    value: 'https://${ai.name}.openai.azure.com/'
  }
  {
    name: 'AZURE_OPENAI_DEPLOYMENT'
    value: 'agent-chat'
  }
  {
    name: 'EVALUATOR_MODEL_DEPLOYMENT'
    value: 'evaluator-judge'
  }
  {
    name: 'AZURE_SEARCH_ENDPOINT'
    value: 'https://${search.name}.search.windows.net'
  }
  {
    name: 'AZURE_SEARCH_INDEX'
    value: 'corpus-prod'
  }
  {
    name: 'APPLICATIONINSIGHTS_CONNECTION_STRING'
    value: insights.properties.ConnectionString
  }
]

resource searchReader 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(search.id, identity.id, searchIndexDataReader)
  scope: search
  properties: {
    principalId: identity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: searchIndexDataReader
  }
}

resource searchContributor 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(principalId)) {
  name: guid(search.id, principalId, searchServiceContributor)
  scope: search
  properties: {
    principalId: principalId
    roleDefinitionId: searchServiceContributor
  }
}

resource searchDataContributor 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(principalId)) {
  name: guid(search.id, principalId, searchIndexDataContributor)
  scope: search
  properties: {
    principalId: principalId
    roleDefinitionId: searchIndexDataContributor
  }
}

resource openAiUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(ai.id, identity.id, cognitiveServicesOpenAiUser)
  scope: ai
  properties: {
    principalId: identity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: cognitiveServicesOpenAiUser
  }
}

resource deployerOpenAiUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(principalId)) {
  name: guid(ai.id, principalId, cognitiveServicesOpenAiUser)
  scope: ai
  properties: {
    principalId: principalId
    roleDefinitionId: cognitiveServicesOpenAiUser
  }
}

resource foundryUserAssignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(project.id, identity.id, foundryUser)
  scope: project
  properties: {
    principalId: identity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: foundryUser
  }
}

resource deployerFoundryUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(principalId)) {
  name: guid(project.id, principalId, foundryUser)
  scope: project
  properties: {
    principalId: principalId
    roleDefinitionId: foundryUser
  }
}

// Scheduled trace evaluation rules run as the project's managed identity.
resource projectIdentityFoundryUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(ai.id, project.id, foundryUser)
  scope: ai
  properties: {
    principalId: project.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: foundryUser
  }
}

// Trace evaluations read the agent's spans, including captured message content,
// from Application Insights as the project's managed identity.
resource projectIdentityInsightsRoles 'Microsoft.Authorization/roleAssignments@2022-04-01' = [
  for role in [reader, privilegedMonitoringDataReader]: {
    name: guid(insights.id, project.id, role)
    scope: insights
    properties: {
      principalId: project.identity.principalId
      principalType: 'ServicePrincipal'
      roleDefinitionId: role
    }
  }
]

resource projectIdentityLogsRoles 'Microsoft.Authorization/roleAssignments@2022-04-01' = [
  for role in [logAnalyticsReader, privilegedMonitoringDataReader]: {
    name: guid(logs.id, project.id, role)
    scope: logs
    properties: {
      principalId: project.identity.principalId
      principalType: 'ServicePrincipal'
      roleDefinitionId: role
    }
  }
]

output AZURE_RESOURCE_GROUP string = resourceGroup().name
output AZURE_LOCATION string = location
output AGENT_APP_NAME string = agentApp.name
output AGENT_ENDPOINT string = 'https://${agentApp.properties.defaultHostName}'
output AGENT_STAGING_ENDPOINT string = 'https://${agentSlot.properties.defaultHostName}'
output EVALUATOR_ENDPOINT string = 'https://${evaluatorApp.properties.defaultHostName}'
output FOUNDRY_PROJECT_ENDPOINT string = 'https://${ai.name}.services.ai.azure.com/api/projects/${project.name}'
output AZURE_SEARCH_ENDPOINT string = 'https://${search.name}.search.windows.net'
output AZURE_SEARCH_INDEX string = 'corpus-prod'
output AZURE_OPENAI_ENDPOINT string = 'https://${ai.name}.openai.azure.com/'
output AZURE_OPENAI_DEPLOYMENT string = 'agent-chat'
output AZURE_EMBEDDING_DEPLOYMENT string = 'text-embedding'
output AZURE_MODEL_ROUTER_BALANCED_DEPLOYMENT string = deployModelRouter ? 'model-router' : ''
output AZURE_MODEL_ROUTER_QUALITY_DEPLOYMENT string = deployModelRouter ? 'model-router-quality' : ''
