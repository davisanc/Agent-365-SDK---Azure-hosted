# Purview Integration Guide - Official Agent Framework SDK

## Overview

This guide explains how to integrate your Agent 365 SDK agent with Microsoft Purview using the official Agent Framework SDK integration. This provides:

- **Data Loss Prevention (DLP)**: Inline blocking of sensitive content
- **Compliance Logging**: Automatic audit of AI interactions
- **Policy Enforcement**: Apply organizational policies to agent behavior
- **Communication Compliance**: Monitor and report on agent communications
- **eDiscovery Support**: Access interaction logs for legal holds

## Prerequisites

1. **Azure Subscription** with:
   - Microsoft Purview account configured
   - Entra ID (formerly Azure AD) access for app registration
   - Appropriate permissions to grant API access

2. **Python 3.10+**

3. **Agent Framework SDK** (specified in requirements.txt)

## Installation

### 1. Register an Entra App

First, you need to register an application in Azure Entra ID:

1. Go to [Azure Portal](https://portal.azure.com)
2. Navigate to **Azure Entra ID** → **App registrations**
3. Click **New registration**
4. Enter name: "Agent Purview Integration"
5. Click **Register**
6. Copy the **Application (client) ID** - you'll need this for `.env`

### 2. Add API Permissions

In your app registration:

1. Click **API permissions** (left menu)
2. Click **Add a permission**
3. Select **Microsoft Graph**
4. Select **Application permissions**
5. Search for and add these permissions:
   - `ProtectionScopes.Compute.All`
   - `ContentActivity.Write`
   - `Content.Process.All`
6. Click **Grant admin consent** for your organization

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

The requirements include:
- `agent-framework-purview` - Official Purview integration
- `azure-identity` - Azure authentication

### 4. Configure Environment Variables

Create a `.env` file in the project root:

```env
# Purview Configuration
PURVIEW_CLIENT_ID=<your-entra-app-client-id>

# Existing Agent 365 Configuration
AZURE_OPENAI_ENDPOINT=https://your-endpoint.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT=your-deployment
AZURE_OPENAI_API_VERSION=2024-02-01
```

### 5. Ensure Azure Authentication

The integration uses `InteractiveBrowserCredential` for authentication. Ensure:

- You're logged in to Azure CLI: `az login` (recommended for development)
- Or set Service Principal credentials: `AZURE_TENANT_ID`, `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET`

## Configuration

### Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `PURVIEW_CLIENT_ID` | Entra app client ID from app registration | Yes |
| `AZURE_OPENAI_ENDPOINT` | Azure OpenAI endpoint URL | Yes |
| `AZURE_OPENAI_DEPLOYMENT` | Azure OpenAI deployment name | Yes |
| `AZURE_OPENAI_API_VERSION` | Azure OpenAI API version | Yes |

### Verifying Configuration

After setting environment variables, verify your setup works:

```bash
python verify_purview_setup.py
```

This checks:
- Environment variables are set correctly
- Azure authentication is working
- Entra app permissions are configured

## Azure Setup

### Prerequisites Check

Before configuring Purview policies, ensure:

1. **Entra App** is registered with required permissions
2. **Purview account** exists in your subscription
3. **Admin consent** is granted for Microsoft Graph permissions

### Configuring Purview DLP Policies

1. Navigate to [Microsoft Purview](https://purview.microsoft.com)
2. Go to **Data Security** → **Compute Policies**
3. Click **Create policy**
4. Configure:
   - **Name**: Policy for your agent
   - **Status**: Enable
   - **Compute app**: Select your Entra app
5. Define DLP rules:
   - **Sensitive data types**: Credit cards, SSNs, PII, etc.
   - **Actions**: Block, Alert, or Log
6. Click **Save**

### Assigning Required Roles

Ensure your user/service principal has:

- **Purview Data Curator** - For policy administration
- **Microsoft Graph permissions** - Already configured via app registration

## How It Works

When you run your agent with Purview integration:

1. **Every prompt** is intercepted by `PurviewPolicyMiddleware`
2. **Policies are evaluated** against Purview rules
3. **Sensitive data** is blocked or flagged based on policy
4. **Interactions are logged** automatically to Purview
5. **Compliance audit trail** is created

## Monitoring AI Interactions

### In Purview Data Security

1. Go to **Data Security** → **Analytics**
2. View:
   - Compute policy violations
   - Data access patterns
   - Compliance trends
3. Export reports for compliance

### In Purview Audit

1. Go to **Governance** → **Audit**
2. Search for agent interactions
3. Filter by:
   - Time range
   - User
   - Event type
4. Review full audit trail

## Event Tracking

The Purview integration automatically logs:

| Event | Details | Visibility |
|-------|---------|-----------|
| **Policy Violation** | DLP rule triggered | Purview Analytics |
| **Prompt Processed** | Input sent to agent | Purview Audit |
| **Response Generated** | Agent output | Purview Audit |
| **User Access** | Who accessed what | Purview Audit |
| **Data Classification** | Sensitive data detected | Purview Insights |

### 2. Agent Response
**Event Type**: `AgentResponse`

Logged when the agent responds to a message.

```json
{
  "eventType": "AgentResponse",
  "userId": "user@contoso.com",
  "response": "Based on the data, Q3 revenue increased by 15%...",
  "latencyMs": 2345,
  "timestamp": "2024-01-15T10:30:48.456789Z",
  "severity": "INFO"
}
```

### 3. Tool Execution
**Event Type**: `ToolExecuted`

Logged when the agent executes a tool.

```json
{
  "eventType": "ToolExecuted",
  "userId": "user@contoso.com",
  "toolName": "query_database",
  "toolInput": {
    "query": "SELECT revenue FROM quarterly_results WHERE quarter='Q3'",
    "database": "analytics"
  },
  "timestamp": "2024-01-15T10:30:46.789012Z",
  "severity": "INFO"
}
```

### 4. Tool Result
**Event Type**: `ToolResult`

Logged when a tool returns results.

## DLP Policies & Rules

### Supported Sensitive Data Types

The integration can detect and block:

- **PII**: Social Security Numbers, passport numbers, driver's license numbers
- **Financial**: Credit card numbers, bank account numbers, routing numbers
- **Healthcare**: Patient IDs, medical record numbers, prescription numbers
- **Identity**: Employee IDs, student IDs, biometric data
- **Custom**: Your organization's custom sensitive data patterns

### Policy Actions

When sensitive data is detected:

- **Block**: Prevent the prompt from being sent to the agent
- **Audit**: Log the attempt but allow it
- **Alert**: Notify administrators and log
- **Redact**: Remove sensitive data before processing

### Example DLP Policy

Configure in Purview:

```
Policy: Block Credit Cards in Agent Prompts
Scope: AI Agent compute
Sensitive data types: Credit Card Number
Action: Block
Notification: Email compliance team
```

## Integration Code

The middleware is automatically integrated in `agent.py`:

```python
from agent_framework.microsoft import PurviewPolicyMiddleware, PurviewSettings

purview_middleware = PurviewPolicyMiddleware(
    credential=InteractiveBrowserCredential(client_id=PURVIEW_CLIENT_ID),
    settings=PurviewSettings(app_name="CollabAgent A365SDK")
)

agent = Agent(
    client=chat_client,
    instructions="...",
    middleware=[purview_middleware]  # Automatic DLP enforcement
)
```

No additional code needed - DLP enforcement is automatic!
    "query": "SELECT * FROM users"
}
```

## Compliance & Retention

### Data Retention

## Compliance & Audit Trail

### Data Retention

Purview automatically maintains your audit trail:

- **Retention Period**: Configured via Purview governance policies
- **Compliance**: Follows your organization's data governance requirements
- **Legal Holds**: Support for eDiscovery and legal holds
- **Export**: Full audit logs exportable for compliance reports

### Configuring Retention

In Microsoft Purview:

1. Go to **Governance** → **Retention Policies**
2. Define retention periods for interaction logs
3. Set deletion rules based on compliance needs
4. Enable export capabilities for auditors

## Troubleshooting

### Entra App Permission Issues

**Problem**: `Insufficient permissions` error

**Solution**:
1. Verify Entra app has all 3 required permissions:
   - `ProtectionScopes.Compute.All`
   - `ContentActivity.Write`
   - `Content.Process.All`
2. Ensure **Grant admin consent** was clicked
3. Wait 5-10 minutes for permissions to propagate

### DLP Policy Not Enforcing

**Problem**: Sensitive data not being blocked

**Solution**:
1. Verify Purview compute policy is **Enabled**
2. Check policy **Scope** includes your agent
3. Verify **Sensitive data types** are configured
4. Check **Actions** are set to Block/Alert
5. Review policy in Purview Data Security dashboard

### Authentication Issues

**Problem**: `Authentication failed`

**Solution**:
1. Check Azure authentication: `az account show`
2. Login if needed: `az login`
3. Verify service principal has Purview permissions
4. Check token expiration if using cached credentials

### No Logs Appearing

**Problem**: Interactions not appearing in Purview

**Solution**:
1. Verify `PURVIEW_CLIENT_ID` is correct
2. Check Entra app permissions are granted
3. Ensure middleware is initialized (check agent logs)
4. Wait 5-10 minutes for logs to appear in Purview

## Performance Considerations

- DLP policy evaluation is fast (< 100ms typically)
- Policies are cached locally for performance
- Blocking doesn't affect non-matching requests
- Typical overhead: < 50ms per interaction

## Security Best Practices

1. **Grant admin consent** only for required permissions
2. **Use Managed Identity** when running on Azure
3. **Limit policy scope** to minimize overhead
4. **Regularly audit** policy violations in Purview
5. **Monitor access** to sensitive data types
6. **Review logs** regularly for suspicious patterns

## Advanced Configuration

### Multiple Policies

Create multiple DLP policies for different scenarios:

```
Policy 1: Block credit cards (strict)
Policy 2: Alert on PII (audit only)
Policy 3: Block healthcare data (very strict)
```

### Custom Sensitive Data Types

In Purview, define custom patterns:

```
Name: Employee SSN Pattern
Pattern: EMP-\d{9}
Classification: ConfidentialEmployee
```

## Support

For issues with:
- **Purview setup**: See [Purview documentation](https://learn.microsoft.com/en-us/purview/)
- **DLP policies**: See [Data Loss Prevention guide](https://learn.microsoft.com/en-us/microsoft-365/compliance/data-loss-prevention-policies)
- **Entra apps**: See [App registration guide](https://learn.microsoft.com/en-us/entra/identity-platform/quickstart-register-app)
- **Agent Framework**: See [Agent Framework docs](https://github.com/microsoft/agent-framework)

## Related Documentation

- [Agent 365 SDK README](./README.md)
- [Agent Code Walkthrough](./AGENT-CODE-WALKTHROUGH.md)
- [Microsoft Purview Documentation](https://learn.microsoft.com/en-us/purview/)
- [Agent Framework Purview Integration](https://learn.microsoft.com/en-us/agent-framework/integrations/purview)
- [Data Loss Prevention in Microsoft 365](https://learn.microsoft.com/en-us/microsoft-365/compliance/data-loss-prevention-policies)
