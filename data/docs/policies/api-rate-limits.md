# KiteDesk API and Webhook Rate Limits

Effective Date: 2026-01-01

## REST API Limits
- Standard workspaces are limited to **120 requests per minute** per API token.
- Enterprise workspaces receive **600 requests per minute** per API token.

## Webhooks
- Failed webhook deliveries are retried with exponential backoff for up to **48 hours** before the endpoint is paused.
