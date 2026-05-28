# Data Retention

## Overview

DevPlatform has clear data retention policies to help you comply with privacy regulations and manage storage efficiently.

## Default Retention Periods

| Data Type | Free Tier | Pro Tier | Enterprise Tier |
|-----------|-----------|----------|-----------------|
| API Request Logs | 7 days | 30 days | 1 year |
| Webhook Delivery Logs | 3 days | 30 days | 90 days |
| Audit Logs | Not available | 90 days | 2 years |
| User Data | Account lifetime | Account lifetime | Account lifetime |
| Deleted Resources | 30 days (soft delete) | 30 days (soft delete) | Configurable |

## Data Deletion

### Automatic Deletion

Data is automatically purged after the retention period expires. This process runs daily at 00:00 UTC.

### Manual Deletion

You can delete data before the retention period expires:

1. **Single Resource**: Use the DELETE endpoint for individual resources
2. **Bulk Deletion**: Use the bulk delete endpoint (up to 1,000 items per request)
3. **Account Data**: Request full account data deletion through support

### Customer Data Deletion Requests

To comply with GDPR and similar regulations:

- Submit deletion requests through Dashboard > Privacy > Data Deletion
- Requests are processed within 72 hours
- Deletion is permanent and cannot be undone
- You will receive email confirmation when deletion is complete

Note: Customer data cannot be deleted immediately on request. The processing time is up to 72 hours to ensure complete removal across all systems including backups.

## Data Export

Before deletion, you can export your data:

- Export formats: JSON, CSV
- Includes all resources, settings, and logs within retention period
- Large exports are delivered via secure download link
- Export requests are processed within 24 hours

## Backup and Recovery

### Backups

- All data is backed up daily
- Backups are retained for 30 days
- Enterprise customers can request extended backup retention

### Recovery

- Self-service recovery available for resources deleted within 30 days (soft delete period)
- Access: Dashboard > Resources > Deleted Items > Restore
- Recovery from backups requires a support ticket (Enterprise only)

## Compliance

DevPlatform data retention policies support:

- GDPR (General Data Protection Regulation)
- CCPA (California Consumer Privacy Act)
- SOC 2 Type II
- ISO 27001

Enterprise customers can configure custom retention periods to meet specific regulatory requirements.

## Data Residency

Data is stored in the following regions:

- Default: US (us-east-1)
- EU: Frankfurt (eu-central-1) - available for Pro and Enterprise
- APAC: Singapore (ap-southeast-1) - Enterprise only

Contact sales to discuss specific data residency requirements.

## Legal Holds

Enterprise customers can place legal holds on specific data:

- Prevents automatic deletion during the hold period
- Requires admin privileges to set and remove holds
- Audit log captures all hold activities
