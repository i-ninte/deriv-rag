# Rate Limits

## Overview

Rate limits protect the platform and ensure fair usage across all customers.

## Rate Limit Tiers

Rate limits vary by pricing plan:

| Plan | Requests per Minute | Requests per Day |
|------|--------------------:|----------------:|
| Free | 10 | 1,000 |
| Pro | 100 | 100,000 |
| Enterprise | 1,000+ | Unlimited |

Enterprise customers can request custom rate limits by contacting their account manager.

## Rate Limit Headers

Every API response includes rate limit information:

```
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1705312800
```

- `X-RateLimit-Limit`: Maximum requests allowed in the current window
- `X-RateLimit-Remaining`: Requests remaining in the current window
- `X-RateLimit-Reset`: Unix timestamp when the limit resets

## Exceeding Rate Limits

When you exceed the rate limit:

1. The API returns HTTP status code 429 (Too Many Requests)
2. The response body contains:
```json
{
  "error": "rate_limit_exceeded",
  "message": "You have exceeded the rate limit. Please retry after 60 seconds.",
  "retry_after": 60
}
```
3. The `Retry-After` header indicates seconds until you can retry

## Handling Rate Limits

Best practices for handling rate limits:

1. **Implement exponential backoff**: Start with 1 second delay, double on each retry
2. **Monitor rate limit headers**: Proactively slow down before hitting limits
3. **Queue requests**: Spread requests evenly over time
4. **Cache responses**: Reduce unnecessary API calls
5. **Use bulk endpoints**: Batch multiple operations when available

## Endpoint-Specific Limits

Some endpoints have additional limits:

| Endpoint | Additional Limit |
|----------|-----------------|
| POST /v1/bulk/* | 100 items per request |
| GET /v1/export | 10 requests per hour |
| POST /v1/upload | 50 MB file size, 10 uploads per minute |

## Burst Allowance

To handle legitimate traffic spikes:

- Pro tier: 2x burst for up to 10 seconds
- Enterprise tier: 5x burst for up to 30 seconds

Burst allowance recharges after 1 minute of normal usage.

## Rate Limit Increase Requests

To request a rate limit increase:

1. Pro customers: Open a support ticket with justification
2. Enterprise customers: Contact your account manager
3. Provide: Current usage patterns, expected peak usage, use case description

Increases are reviewed within 2 business days.

## Monitoring Usage

Track your API usage in the dashboard:

- Real-time usage graphs
- Historical usage data (30 days for Pro, 1 year for Enterprise)
- Alert configuration for usage thresholds
- Export usage data as CSV
