# infra-lab

[English](#english) | [Русский](#русский)

---

## Русский

### Описание

`infra-lab` — монорепозиторий с модульными компонентами для отработки навыков **Observability** (мониторинг, алертинг, визуализация) и управления логами. В репозитории собраны в единую систему:

1. **Observability stack** — Prometheus + Alertmanager + Grafana + node_exporter + postgres_exporter + PostgreSQL, точка входа через Nginx.
2. **bash-report** — Bash/awk анализатор `access.log` nginx (статусы, топ URL/IP), запускаемый вручную или через cron.

Каждый компонент живёт в своей папке и имеет собственный README, но вместе образует один учебный стенд.

### Компоненты

| Компонент | Папка | Назначение |
|-----------|-------|------------|
| Observability stack | `/` (корень) | Мониторинг и алертинг хоста, БД и контейнеров |
| Grafana дашборды | `config/grafana/provisioning/dashboards/` | Предустановленные дашборды (CPU, RAM, Disk, сеть) |
| Nginx reverse proxy | `config/nginx/` | Единая точка входа: `/`, `/grafana/`, `/prometheus/` |
| Nginx access-log отчёт | `bash-report/` | Отчёт по `access.log` (коды ответов, топ URL/IP) |
| Тестовые данные | `seed.sql` | 50 000 транзакций в PostgreSQL для демо-дашбордов |

### Стек

| Компонент | Версия |
|-----------|--------|
| Nginx | `1.27-alpine` |
| Prometheus | `v2.55.0` |
| Alertmanager | `v0.27.0` |
| node_exporter | `1.8.2` |
| postgres_exporter | `v0.15.0` |
| PostgreSQL | `16` |
| Grafana | `11.4.0` |

### Архитектура

```mermaid
flowchart LR
    Browser["Browser"] --> Nginx["Nginx (reverse proxy)"]
    Nginx -->|"GET /grafana/"| Grafana["Grafana"]
    Nginx -->|"GET /prometheus/"| Prometheus["Prometheus"]
    Prometheus -->|"scrape: node_exporter:9100 / postgres_exporter:9187"| NodeExporter["node_exporter"]
    Prometheus -->|"scrape: postgres_exporter:9187"| PostgresExporter["postgres_exporter"]
    Prometheus -->|"scrape: localhost:9090"| PrometheusSelf["Prometheus"]
    Prometheus -->|"scrape: alertmanager:9093"| Alertmanager["Alertmanager"]
    Grafana -->|"query metrics"| Prometheus
    Grafana -->|"query metrics"| Postgres["PostgreSQL"]
```

### Быстрый старт

```bash
# 1. Клонирование
git clone https://github.com/danarieel/infra-lab.git
cd infra-lab

# 2. Запуск мониторинг-стека
docker compose up -d
```

Дождитесь, пока все сервисы не перейдут в статус `healthy` (см. `docker compose ps`).

### Доступные сервисы

| Сервис | URL | Примечание |
|--------|-----|------------|
| Grafana | `http://localhost:8080/grafana/` | логин: admin / admin |
| Prometheus | `http://localhost:8080/prometheus/` | UI самоотслеживания |
| Alertmanager | `http://127.0.0.1:9093` | loopback-only, маршрутизация алертов |
| PostgreSQL | `127.0.0.1:5433` (demo/demo) | loopback-only, доступна для psql |

### bash-report — отчёт по логам Nginx

```bash
cd bash-report
./report.sh sample/access.log report.txt
```

Переменная `TOP_N` задаёт количество топ-записей (по умолчанию 5). Пример cron (каждые 5 минут):

```bash
*/5 * * * * /path/to/report.sh /var/log/nginx/access.log /var/log/report.txt
```

### Сценарии отладки (Observability)

| Цель | Команда | Ожидаемый алерт |
|------|---------|-----------------|
| Убить node_exporter | `docker stop infra-lab-node-exporter` | InstanceDown (через 30 с) |
| Убить postgres_exporter | `docker stop infra-lab-postgres-exporter` | PostgresExporterDown (через 30 с) |
| Нагрузить CPU | `docker run --rm -it --cpus=2 ...` | HighCPUUsage (через 5 мин) |
| Забить диск | `dd if=/dev/zero of=/tmp/fill bs=1M ...` | DiskSpaceLow (через 5 мин) |

### Что ломалось и как починил

<!-- TODO(owner): fill in with real problems from my own debugging log -->

### Ограничения

- Нет HTTPS (только HTTP)
- Дефолтные учётные данные: Grafana `admin/admin`, PostgreSQL `demo/demo`; менять через `.env` (см. `.env.example`)
- Данные PostgreSQL только через `seed.sql`
- Алерты остаются в UI Alertmanager (нет внешней почты/Slack)
- node_exporter на Docker Desktop показывает сетевые метрики Docker VM, а не физическую машину
- Нет метрик контейнеров (нет cAdvisor); панель “Running Containers” не подлежит проверке

### Лицензия

MIT

---

## English

### Description

`infra-lab` — a monorepo with modular components for practicing **Observability** (monitoring, alerting, visualization) and log management. The repository brings together a single system:

1. **Observability stack** — Prometheus + Alertmanager + Grafana + node_exporter + postgres_exporter + PostgreSQL, with Nginx as a single entry point.
2. **bash-report** — Bash/awk analyzer of nginx `access.log` (status codes, top URLs/IPs), runnable manually or via cron.

Each component lives in its own folder with its own README, but together they form one learning lab.

### Components

| Component | Folder | Purpose |
|-----------|--------|---------|
| Observability stack | `/` (root) | Monitoring and alerting for host, DB and containers |
| Grafana dashboards | `config/grafana/provisioning/dashboards/` | Pre-installed dashboards (CPU, RAM, Disk, network) |
| Nginx reverse proxy | `config/nginx/` | Single entry point: `/`, `/grafana/`, `/prometheus/` |
| Nginx access-log report | `bash-report/` | Report from `access.log` (status codes, top URLs/IPs) |
| Test data | `seed.sql` | 50k transactions in PostgreSQL for demo dashboards |

### Repository layout

```text
infra-lab/
├── README.md
├── docker-compose.yml
├── .env.example
├── seed.sql
├── LICENSE
├── .gitattributes
├── .github/
│   └── workflows/
│       └── validate.yml
├── config/
│   ├── nginx/
│   ├── prometheus/
│   ├── alertmanager/
│   └── grafana/
└── bash-report/
```

### Architecture

```
                                ┌─────────────┐
                                │   browser   │
                                └──────┬──────┘
                                       │ HTTP :8080
                         ┌─────────────▼─────────────┐
                         │      Nginx (proxy)        │
                         │   /        → index.html   │
                         │   /grafana/   → Grafana   │
                         │   /prometheus/ → Prometheus│
                         └─────────────┬─────────────┘
                                       │
           ┌───────────────────────────┼───────────────────────────┐
           │                           │                           │
   ┌───────▼───────┐   ┌───────▼───────┐   ┌───────▼───────┐   ┌───────▼───────┐
   │ Grafana:3000  │   │ Prometheus:9090│   │Alertmanager:9093│   │  PostgreSQL │
   │   dashboards  │   │ metrics+alerts │   │ alert routing   │   │  demo/demo  │
   └───────▲───────┘   └───────▼───────┘   └───────▲───────┘   └───────▲───────┘
           │                   │                   │                   │
   ┌───────┴───────┐   ┌───────┴───────┐   ┌───────┴───────┐
   │   node_exporter│   │postgres_exporter│
   │  host metrics  │   │   DB metrics    │
   └───────────────┘   └─────────────────┘
```

### Quick Start

```bash
# 1. Clone
git clone https://github.com/danarieel/infra-lab.git
cd infra-lab

# 2. Start monitoring stack
docker compose up -d
```

Wait until all services are `healthy` (see `docker compose ps`).

### Available Services

| Service | URL | Note |
|---------|-----|------|
| Grafana | `http://localhost:8080/grafana/` | login: admin / admin |
| Prometheus | `http://localhost:8080/prometheus/` | self-monitoring UI |
| Alertmanager | `http://127.0.0.1:9093` | loopback-only, alert routing UI |
| PostgreSQL | `127.0.0.1:5433` (demo/demo) | loopback-only, available for psql |

### bash-report — Nginx access.log Report

```bash
cd bash-report
./report.sh sample/access.log report.txt
```

The `TOP_N` variable sets the number of top entries (default: 5). Cron example (every 5 minutes):

```bash
*/5 * * * * /path/to/report.sh /var/log/nginx/access.log /var/log/report.txt
```

### Debugging Scenarios (Observability)

| Goal | Command | Expected Alert |
|------|---------|----------------|
| Kill node_exporter | `docker stop infra-lab-node-exporter` | InstanceDown (after 30 s) |
| Kill postgres_exporter | `docker stop infra-lab-postgres-exporter` | PostgresExporterDown (after 30 s) |
| Spike CPU | `docker run --rm --name cpu-load --cpus=2 alpine:3.20 sh -c 'timeout 120 sh -c "while :; do :; done" & timeout 120 sh -c "while :; do :; done" & wait'` | HighCPUUsage (after 5 min) |
| Fill disk | `dd if=/dev/zero of=/tmp/infra_lab_fill bs=1M count=1024 && rm -f /tmp/infra_lab_fill` | DiskSpaceLow (after 5 min) |

### What broke and how I fixed it

<!-- TODO(owner): fill in with real problems from my own debugging log -->

### Limitations

- No HTTPS (HTTP only)
- Default credentials: Grafana `admin/admin`, PostgreSQL `demo/demo`; change via `.env` (see `.env.example`)
- PostgreSQL data only via `seed.sql`
- Alerts remain in Alertmanager UI (no external mail/Slack)
- node_exporter on Docker Desktop shows network metrics for the Docker VM, not the physical host
- No container metrics (no cAdvisor); the “Running Containers” panel cannot be verified

### License

MIT
