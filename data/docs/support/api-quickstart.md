# API and Webhooks Quickstart

Authenticate every REST request using your workspace bearer token.

- **Rate Limit:** Standard workspaces can send up to 60 requests per minute per token.
- **Webhook Retries:** If your endpoint returns a non-2xx status, KiteDesk retries delivery for up to 72 hours.
- **Pagination:** Use the `cursor` query parameter to page through large ticket lists.
