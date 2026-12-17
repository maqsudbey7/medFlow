# MedFlow — Deployment Architecture

No application exists yet. This is the target; commands are added in Phase 3 and verified in Phase 18.

| Env | Where | Data |
|---|---|---|
| development | Docker Compose: api, worker, postgres, redis, minio, frontend | synthetic |
| staging | one VM, production-like | synthetic |
| production | provider meeting data-location rules (Uzbekistan recommended) | real |

Start with an application VM (proxy, two API instances, worker) and a separate database VM with WAL archiving.

## Pipeline
Pull request → CI → merge → build images → staging → smoke tests → manual approval → backup → `alembic upgrade head` → rolling restart → health checks. Migrations are backward compatible (expand, migrate, contract).

## Configuration
Environment variables; `.env.example` lists names only; production refuses to start with development keys.

## Operations
`/health/live`, `/health/ready`; Prometheus and Grafana; structured logs; self-hosted error tracking; alerts for errors, latency, queue depth, backup failure, disk, certificate expiry.

## Backup and restore
Daily base backup, continuous WAL, storage copy, encrypted; monthly restore drill measured against RPO 15 min and RTO 4 h.

## Netlify
Publishes only this documentation site (`npm run build` → `site/`). The application cannot run there.
