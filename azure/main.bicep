// RGPD: All resources provisioned in westeurope to comply with EU data residency requirements
targetScope = 'resourceGroup'

@description('Location for all resources — must be EU for RGPD compliance')
param location string = 'westeurope'

@description('Environment name (dev, staging, prod)')
param environmentName string = 'dev'

@description('PostgreSQL admin password')
@secure()
param postgresAdminPassword string

@description('Dashboard admin password')
@secure()
param dashboardPassword string

var prefix = 'csih2-${environmentName}'

// ── Container Registry ──────────────────────────────────────────────────────
resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: replace('${prefix}acr', '-', '')
  location: location
  sku: { name: 'Basic' }
  properties: { adminUserEnabled: true }
}

// ── Key Vault ────────────────────────────────────────────────────────────────
resource kv 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: '${prefix}-kv'
  location: location
  properties: {
    sku: { family: 'A', name: 'standard' }
    tenantId: subscription().tenantId
    enableRbacAuthorization: true
    // RGPD: soft-delete enabled to prevent accidental PII secret loss
    enableSoftDelete: true
    softDeleteRetentionInDays: 90
  }
}

resource kvSecretDbPassword 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: kv
  name: 'postgres-password'
  properties: { value: postgresAdminPassword }
}

resource kvSecretDashboard 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: kv
  name: 'dashboard-password'
  properties: { value: dashboardPassword }
}

// ── PostgreSQL Flexible Server (RGPD: EU region) ─────────────────────────────
resource pgServer 'Microsoft.DBforPostgreSQL/flexibleServers@2023-06-01-preview' = {
  name: '${prefix}-pg'
  location: location // RGPD: westeurope — EU data residency
  sku: { name: 'Standard_B1ms', tier: 'Burstable' }
  properties: {
    version: '16'
    administratorLogin: 'csih_admin'
    administratorLoginPassword: postgresAdminPassword
    storage: { storageSizeGB: 32 }
    backup: {
      backupRetentionDays: 7
      geoRedundantBackup: 'Disabled'
    }
    highAvailability: { mode: 'Disabled' }
  }
}

resource pgDatabase 'Microsoft.DBforPostgreSQL/flexibleServers/databases@2023-06-01-preview' = {
  parent: pgServer
  name: 'csih'
  properties: { charset: 'UTF8', collation: 'en_US.utf8' }
}

// ── Container Apps Environment ───────────────────────────────────────────────
resource logWorkspace 'Microsoft.OperationalInsights/workspaces@2022-10-01' = {
  name: '${prefix}-logs'
  location: location
  properties: { sku: { name: 'PerGB2018' }, retentionInDays: 30 }
}

resource caEnv 'Microsoft.App/managedEnvironments@2023-05-01' = {
  name: '${prefix}-env'
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logWorkspace.properties.customerId
        sharedKey: logWorkspace.listKeys().primarySharedKey
      }
    }
  }
}

// ── API Container App ────────────────────────────────────────────────────────
resource apiApp 'Microsoft.App/containerApps@2023-05-01' = {
  name: '${prefix}-api'
  location: location
  properties: {
    managedEnvironmentId: caEnv.id
    configuration: {
      ingress: {
        external: true
        targetPort: 5000
        transport: 'http'
      }
      registries: [{ server: acr.properties.loginServer, username: acr.name, passwordSecretRef: 'acr-password' }]
      secrets: [
        { name: 'acr-password', value: acr.listCredentials().passwords[0].value }
        { name: 'pg-password', value: postgresAdminPassword }
        { name: 'dashboard-password', value: dashboardPassword }
      ]
    }
    template: {
      containers: [{
        name: 'api'
        image: '${acr.properties.loginServer}/csih2-api:latest'
        resources: { cpu: json('0.5'), memory: '1Gi' }
        env: [
          { name: 'POSTGRES_HOST', value: pgServer.properties.fullyQualifiedDomainName }
          { name: 'POSTGRES_DB', value: 'csih' }
          { name: 'POSTGRES_USER', value: 'csih_admin' }
          { name: 'POSTGRES_PASSWORD', secretRef: 'pg-password' }
          { name: 'DASHBOARD_PASSWORD', secretRef: 'dashboard-password' }
          { name: 'DASHBOARD_USER', value: 'admin' }
          // AZURE: replace OLLAMA_HOST with Azure OpenAI endpoint
          // See api/app/routes/chatbot.py — look for "# AZURE:" comments
          { name: 'OLLAMA_HOST', value: 'https://YOUR_AZURE_OPENAI_ENDPOINT' }
        ]
      }]
      scale: { minReplicas: 1, maxReplicas: 3 }
    }
  }
}

// ── Worker Container App ─────────────────────────────────────────────────────
resource workerApp 'Microsoft.App/containerApps@2023-05-01' = {
  name: '${prefix}-worker'
  location: location
  properties: {
    managedEnvironmentId: caEnv.id
    configuration: {
      registries: [{ server: acr.properties.loginServer, username: acr.name, passwordSecretRef: 'acr-password' }]
      secrets: [
        { name: 'acr-password', value: acr.listCredentials().passwords[0].value }
        { name: 'pg-password', value: postgresAdminPassword }
      ]
    }
    template: {
      containers: [{
        name: 'worker'
        image: '${acr.properties.loginServer}/csih2-worker:latest'
        resources: { cpu: json('0.25'), memory: '0.5Gi' }
        env: [
          { name: 'POSTGRES_HOST', value: pgServer.properties.fullyQualifiedDomainName }
          { name: 'POSTGRES_DB', value: 'csih' }
          { name: 'POSTGRES_USER', value: 'csih_admin' }
          { name: 'POSTGRES_PASSWORD', secretRef: 'pg-password' }
          // RGPD: use Azure Communication Services (EU region) for production email
          { name: 'SMTP_HOST', value: 'YOUR_ACS_SMTP_ENDPOINT' }
          { name: 'SMTP_PORT', value: '587' }
        ]
      }]
      scale: { minReplicas: 1, maxReplicas: 1 }
    }
  }
}

// ── n8n Container App ────────────────────────────────────────────────────────
resource n8nApp 'Microsoft.App/containerApps@2023-05-01' = {
  name: '${prefix}-n8n'
  location: location
  properties: {
    managedEnvironmentId: caEnv.id
    configuration: {
      ingress: { external: true, targetPort: 5678, transport: 'http' }
      registries: [{ server: acr.properties.loginServer, username: acr.name, passwordSecretRef: 'acr-password' }]
      secrets: [{ name: 'acr-password', value: acr.listCredentials().passwords[0].value }]
    }
    template: {
      containers: [{
        name: 'n8n'
        image: 'n8nio/n8n:latest'
        resources: { cpu: json('0.5'), memory: '1Gi' }
        env: [
          { name: 'N8N_BASIC_AUTH_ACTIVE', value: 'true' }
          { name: 'N8N_BASIC_AUTH_USER', value: 'admin' }
          { name: 'GENERIC_TIMEZONE', value: 'Europe/Madrid' }
        ]
      }]
      scale: { minReplicas: 1, maxReplicas: 1 }
    }
  }
}

output apiUrl string = 'https://${apiApp.properties.configuration.ingress.fqdn}'
output n8nUrl string = 'https://${n8nApp.properties.configuration.ingress.fqdn}'
output acrLoginServer string = acr.properties.loginServer
