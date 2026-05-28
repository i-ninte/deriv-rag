# Webhooks

## Overview

Webhooks allow your application to receive real-time notifications when events occur in DevPlatform.

## Setting Up Webhooks

1. Navigate to Settings > Webhooks in the dashboard
2. Click "Add Endpoint"
3. Enter your endpoint URL (must be HTTPS)
4. Select the events you want to receive
5. Save the configuration

Your endpoint must respond with a 2xx status code within 30 seconds.

## Webhook Events

Available event types:

### Resource Events
- `resource.created` - A new resource was created
- `resource.updated` - A resource was modified
- `resource.deleted` - A resource was removed

### User Events
- `user.signed_up` - A new user registered
- `user.updated` - User profile was changed
- `user.deleted` - User account was removed

### Billing Events
- `invoice.created` - New invoice generated
- `payment.succeeded` - Payment was successful
- `payment.failed` - Payment failed

## Webhook Payload

All webhook payloads follow this structure:

```json
{
  "id": "evt_123456",
  "type": "resource.created",
  "created_at": "2024-01-15T10:30:00Z",
  "data": {
    "object": { ... }
  }
}
```

## Webhook Security

All webhook requests include a signature header for verification:

- Header: `X-DevPlatform-Signature`
- Algorithm: HMAC-SHA256
- The signing secret is available in your webhook settings

Verify the signature by computing HMAC-SHA256 of the raw request body using your signing secret.

## Delivery and Retry Policy

- First delivery attempt: Immediate
- Retry schedule: 1 minute, 5 minutes, 30 minutes, 2 hours, 24 hours
- Maximum retry attempts: 5
- Failed deliveries after all retries are logged but not retried further

## Webhook Delivery Logs

Delivery logs are retained for different periods based on your plan:

- Free tier: 3 days
- Pro tier: 30 days
- Enterprise tier: 90 days

Logs include:
- Timestamp
- Event type
- HTTP status code
- Response body (first 1KB)
- Delivery latency

Access logs from Dashboard > Webhooks > Delivery Logs.

## Rate Limits

Webhook delivery is subject to the following limits:

- Maximum 1,000 deliveries per minute per endpoint
- Maximum payload size: 256 KB
- Timeout: 30 seconds

## Best Practices

- Always verify webhook signatures
- Respond quickly (under 5 seconds ideally)
- Use a queue to process webhooks asynchronously
- Implement idempotency using the event ID
- Monitor your endpoint health
