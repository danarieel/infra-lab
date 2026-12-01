# infra-lab

[English](#english) | [Русский](#русский)

---

## Русский

### Описание

`infra-lab` — монодиспозиторий с модульными компонентами для отработки навыков **Observability** (мониторинг, алертинг, визуализация) и управления логами. В репозитории собраны в единую систему:

1. **Observability stack** — Prometheus + Alertmanager + Grafana + node_exporter + postgres_exporter + PostgreSQL, точка входа через Nginx.
2. **bash-report** — Bash/awk анализатор `access.log` nginx (статусы, топ URL/IP), запускаемый вручную или через cron.

Каждый компонент живёт в своей папке и имеет собственный README, но вместе образует один учебный стенд.

### Компоненты

| Компонент | Папка | Назначение |
|-----------|-------|------------|
| Observability stack | `/` (корень) | Мониторинг и алертинг хоста, БД и контейнеров |
| Grafana дашборды | `config/grafana/provisioning/dashboards/` | Предустановленные дашборды (CPU, RAM, Disk, сеть, контейнеры) |
| Nginx reverse proxy | `config/nginx/` | Единая точка входа: `/`, `/grafana/`, `/prometheus/` |
| Nginx access-log отчёт | `bash-report/` | Отчёт по `access.log` (коды ответов, топ URL/IP) |
| Тестовые данные | `seed.sql` | 50 000 транзакций в PostgreSQL для демо-дашбордов |

### Архитектура

```
                               ┌─────────────┐
                               │   браузер   │
                               └──────┬──────┘
                                      │ HTTP :8080
                        ┌─────────────▼─────────────┐
                        │        Nginx (proxy)      │
                        │   /        → index.html   │
                        │   /grafana/   → Grafana   │
                        │   /prometheus/ → Prometheus│
                        └─────────────┬─────────────┘
                                      │
           ┌──────────────────────────┼──────────────────────────┐
           │                          │                          │
   ┌───────▼───────┐   ┌───────▼───────┐   ┌───────▼───────┐   ┌───────▼───────┐
   │ Grafana:3000  │   │ Prometheus:9090│   │Alertmanager:9093│   │  PostgreSQL │
   │  дашборды     │   │  метрики+алерты│   │  роутинг алертов │   │  demo/demo  │
   └───────▲───────┘   └───────▲───────┘   └───────▲───────┘   └───────▲───────┘
           │                   │                   │                   │
   ┌───────┴───────┐   ┌───────┴───────┐   ┌───────┴───────┐
   │   node_exporter│   │postgres_exporter│
   │  метрики хоста │   │  метрики БД     │
   └───────────────┘   └─────────────────┘
```

### Быстрый старт

```bash
# 1. Клонирование
git clone https://github.com/danarieel/infra-lab.git
cd infra-lab

# 2. Запуск мониторинг-стека
docker compose up -d
```

Подождите 2–3 минуты, пока все сервисы инициализируются.

### Доступные сервисы

| Сервис | URL | Примечание |
|--------|-----|------------|
| Grafana | `http://localhost:8080/grafana/` | логин: admin / admin |
| Prometheus | `http://localhost:8080/prometheus/` | UI самоотслеживания |
| Alertmanager | `http://localhost:9093` (прямо) или через Nginx | маршрутизация алертов |
| PostgreSQL | `localhost:5433` (demo/demo) | доступна извне |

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

### Ограничения

- Нет HTTPS (только HTTP)
- Нет авторизации для Prometheus/Alertmanager (dev-режим admin/admin)
- Данные PostgreSQL только через `seed.sql`
- Алерты остаются в UI Alertmanager (нет внешней почты/Slack)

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
| Grafana dashboards | `config/grafana/provisioning/dashboards/` | Pre-installed dashboards (CPU, RAM, Disk, network, containers) |
| Nginx reverse proxy | `config/nginx/` | Single entry point: `/`, `/grafana/`, `/prometheus/` |
| Nginx access-log report | `bash-report/` | Report from `access.log` (status codes, top URLs/IPs) |
| Test data | `seed.sql` | 50k transactions in PostgreSQL for demo dashboards |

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

Wait 2–3 minutes for all services to initialize.

### Available Services

| Service | URL | Note |
|---------|-----|------|
| Grafana | `http://localhost:8080/grafana/` | login: admin / admin |
| Prometheus | `http://localhost:8080/prometheus/` | self-monitoring UI |
| Alertmanager | `http://localhost:9093` (direct) or via Nginx | alert routing UI |
| PostgreSQL | `localhost:5433` (demo/demo) | external access |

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
| Spike CPU | `docker run --rm -it --cpus=2 ...` | HighCPUUsage (after 5 min) |
| Fill disk | `dd if=/dev/zero of=/tmp/fill bs=1M ...` | DiskSpaceLow (after 5 min) |

### Limitations

- No HTTPS (HTTP only)
- No auth for Prometheus/Alertmanager (dev mode admin/admin)
- PostgreSQL data only via `seed.sql`
- Alerts remain in Alertmanager UI (no external mail/Slack)

### License

MIT
