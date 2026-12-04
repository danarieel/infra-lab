# Service catalog

This inventory describes the repository's current Compose stack. It is not a declaration that every component is production-ready. Update this file whenever a long-running service is added, removed or changes its data/access model.

## Current services

| Service | Role | Start mode | Host exposure | Persistent state | Dependencies / notes |
|---|---|---|---|---|---|
| nginx | Local reverse proxy and landing page | Core | `127.0.0.1:8080` | None | Routes to Grafana and Prometheus; HTTP only |
| prometheus | Metrics collection and rule evaluation | Core | Internal only | `prometheus-data` | Scrapes Prometheus, node_exporter, Alertmanager and postgres_exporter |
| alertmanager | Alert grouping and routing | Core | `127.0.0.1:9093` | No volume configured | Uses a no-op receiver; external delivery is not configured |
| grafana | Dashboards and data exploration | Core | Via Nginx | `grafana-data` | Prometheus and PostgreSQL datasources are provisioned |
| node_exporter | Host/VM metrics | Core | Internal only | None | Uses host PID namespace and read-only host mounts; Docker Desktop reports VM-level context |
| postgres_exporter | PostgreSQL metrics | Core | Internal only | None | Reads PostgreSQL credentials from Compose environment |
| db (PostgreSQL) | Relational database for the lab | Core | `127.0.0.1:5433` | `pgdata` | Demo seed SQL is applied on first volume initialization |
| tg-autoreply | Telegram Business bot | Optional `bot` profile | No inbound port | `bot-data` | Outbound Telegram/OpenRouter; dry-run default; local prompt directory mounted read-only |
| bash-report | Nginx access-log analyzer | Manual utility | None | Output file supplied by operator | Not a long-running service |

## Current platform gaps

- All core services share one Docker bridge network; service-level network segmentation is not implemented.
- No TLS or VPN access layer is configured.
- Alertmanager has no real notification receiver.
- No off-host backup job or restore procedure exists yet.
- Prometheus retention and resource budgets are not explicitly tuned for a real server.
- There is no independent external uptime monitor for total host failure.
- Container-level metrics and centralized log aggregation are not configured.
- The current Compose stack is a local learning foundation, not a finished production server.

## Required fields for every future service

Before adding a service, fill in:

| Field | What to record |
|---|---|
| Purpose | Why this service belongs on the server and who/what uses it |
| Criticality | Critical, important or disposable |
| Start mode | Always-on, optional profile, scheduled job or manual |
| Image/source | Repository, version and eventually immutable digest |
| Identity | Container user/UID and required Linux capabilities |
| Network | Networks joined, inbound ports and outbound destinations |
| Exposure | Loopback, VPN/private network or public; explain why |
| Secrets | Names and injection method only; never values |
| Persistent data | Volumes, bind mounts and config files |
| Backup | What is backed up, frequency, retention and off-host location |
| Restore | Tested recovery procedure and expected recovery point |
| Health | Healthcheck, metrics and alert conditions |
| Resources | CPU, RAM, disk and process limits |
| Update | Update procedure, migration notes and rollback |
| Failure impact | What breaks if the service or its dependencies fail |

## Review rule

A service is not considered integrated just because `docker compose up` succeeds. Its access surface, identity, data lifecycle, backup/restore, health monitoring and update path must also be understood.
