# MedFlow — Security Architecture and Policy

## Threats
Cross-tenant access; stolen staff credentials; malicious insider; unattended clinic computer; forged payment callbacks; malicious uploads; leaks through logs or backups; ransomware.

## Authentication and sessions
- Argon2id (memory ≥ 64 MB, tuned on target hardware); minimum 10 characters; breached-password check.
- Access token 10 minutes. Refresh token random 256-bit, stored hashed, rotated each use, 30-day limit; reuse revokes the family.
- Cookie HttpOnly, Secure, SameSite=Strict; CSRF token and Origin check.
- Deactivation or role change revokes sessions. Idle lock after 15 minutes (configurable).
- MFA mandatory for super admin and owner. Login rate limit with growing delay.

## Authorisation
Deny by default. Every route declares a permission; CI fails for any route without one. Own/assigned scope is applied in queries, not only in the UI.

## Data protection
- TLS 1.2+ with HSTS; encrypted disks and backups.
- Integration and MFA secrets encrypted by the application; keys outside the database.
- CSP without inline scripts, nosniff, Referrer-Policy, frame-ancestors none; CORS allow-list.
- Bound SQL parameters; no raw HTML from user text.
- Uploads: type verified by content, size limit, malware scan, random keys, private bucket.
- Logs contain ids, never names, phones, notes or tokens.
- Exports are permission-gated, audited and expire.

## Audit
Append-only hash-chained `audit_logs`; the application role cannot update or delete. Patient record reads are logged.

## Platform staff
Super admin sees tenant metadata and technical metrics only. Medical data needs a clinic-approved, time-limited, audited grant. Production database access is individual and logged.

## Backup and incidents
Continuous WAL archiving, daily encrypted full backup, second location meeting data-location rules, monthly restore test. Incident: contain, preserve evidence, assess tenants, notify within legal deadlines, post-mortem.

## Supply chain
Pinned dependencies, dependency and secret scanning, non-root images, `.env` never committed.

## Retention
Stated per table group in DATABASE_DESIGN.md. Medical and accounting periods must be set by a lawyer before production.
