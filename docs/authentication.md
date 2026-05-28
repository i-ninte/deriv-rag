# Authentication

## Overview

DevPlatform supports multiple authentication methods to secure your API access.

## API Key Authentication

API keys are the simplest way to authenticate requests.

- Generate API keys from the dashboard under Settings > API Keys
- Include the key in the `X-API-Key` header
- Keys can be scoped to specific permissions (read, write, admin)
- Each account can have up to 10 active API keys
- Keys can be revoked at any time from the dashboard

Example request:
```
curl -H "X-API-Key: your_api_key_here" https://api.devplatform.io/v1/resources
```

## OAuth 2.0

For applications that need to act on behalf of users, we support OAuth 2.0.

Supported grant types:
- Authorization Code (recommended for web apps)
- Client Credentials (for server-to-server)
- PKCE (recommended for mobile and single-page apps)

OAuth endpoints:
- Authorization: `https://auth.devplatform.io/oauth/authorize`
- Token: `https://auth.devplatform.io/oauth/token`
- Revoke: `https://auth.devplatform.io/oauth/revoke`

Access tokens expire after 1 hour. Refresh tokens expire after 30 days.

## JWT Tokens

For microservices architectures, we support JWT-based authentication.

- Tokens are signed using RS256 algorithm
- Public keys available at `https://auth.devplatform.io/.well-known/jwks.json`
- Tokens must include `iss`, `sub`, `exp`, and `aud` claims
- Maximum token lifetime: 24 hours

## Multi-Factor Authentication (MFA)

MFA is available for dashboard access and can be required for API operations.

Supported MFA methods:
- TOTP (Time-based One-Time Password) via authenticator apps
- SMS verification (Pro and Enterprise tiers only)
- Hardware security keys (Enterprise tier only)

## IP Allowlisting

Enterprise customers can restrict API access to specific IP addresses.

- Configure IP ranges in the dashboard under Security > IP Allowlist
- Supports both IPv4 and IPv6
- Changes take effect within 5 minutes

## Security Best Practices

- Rotate API keys every 90 days
- Use the minimum required permissions
- Enable MFA for all team members
- Monitor the audit log for suspicious activity
- Use environment variables to store credentials, never hardcode them
