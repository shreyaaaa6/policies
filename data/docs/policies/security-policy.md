# KiteDesk Security and Data Retention Policy

Effective Date: 2026-01-01

## Account Deletion and Data Retention
- When a workspace is deleted, customer data is held in soft-delete for **30 days** before permanent purge.
- Audit logs for deleted workspaces are purged on the same **30-day** schedule.

## Authentication and Sessions
- Admin and Billing roles must enable multi-factor authentication (MFA).
- Admin console sessions expire automatically after **12 hours** of inactivity.
