# infra-lab

[English](#english) | [Русский](#русский)

---

## Русский

### Описание

`infra-lab` — учебная лаборатория для отработки навыков **Observability** (мониторинг, логирование, алертинг). Реалистичный стенд, собранный в Docker Compose, который содержит всё необходимое для проверки гипотез:

- **Сбор метрик**: node_exporter (метрики хоста/VM), postgres_exporter (метрики БД)
- **Хранение и алертинг**: Prometheus + Alertmanager
- **Визуализация**: Grafana с предустановленными дашбордами (провайдженг) по CPU, RAM, Disk, сети, контейнерам и состоянии PostgreSQL
- **Точка входа**: nginx как reverse proxy с рутами `/`, `/grafana`, `/prometheus`

### Стек

| Компонент | Технология |
|-----------|------------|
| Контейнеризация | Docker 29.x / Docker Compose v2 |
| Reverse proxy | Nginx 1.27 |
| Сбор метрик | Prometheus v2.55, node_exporter, postgres_exporter |
| Алертинг | Alertmanager v0.27 |
| Визуализация | Grafana v11 |
| База данных | PostgreSQL 16 |

### Быстрый старт

```bash
# Клонирование (если еще нет)
git clone <url> infra-lab
cd infra-lab

# Запуск стенда
docker compose up -d
```

Подождите 2–3 минуты, пока все сервисы поднимутся и инициализируются.

### Доступные сервисы

| Сервис | URL | Примечание |
|--------|-----|------------|
| Grafana | `http://localhost:8080/grafana/` | `admin/admin` |
| Prometheus | `http://localhost:8080/prometheus/` | UI самоотслеживания |
| Alertmanager | `http://localhost:8080/` (через nginx) | или `http://localhost:9093` напрямую |
| PostgreSQL | `localhost:5433` (demo/demo) | доступна извне |

### Проверка алертов

After `docker compose up`:

1. Зайдите в **Alertmanager** по адресу `http://localhost:9093` — должны отображаться алерты.
2. Чтобы проверить **InstanceDown**: `docker stop infra-lab-node-exporter-1` — через 30s алерт InstanceDown сработает.
3. Чтобы проверить **HighCPUUsage**: ограничьте CPU node_exporter или просто подождите — при нагрузке алерт сработает.

### Сценарии отладки

| Цель | Сценарий |
|------|----------|
| Убить node_exporter | `docker stop infra-lab-node-exporter-1` → InstanceDown → Alertmanager |
| Забить CPU | Запустите контейнер с высокой нагрузкой и наблюдите HighCPUUsage |
| Проверить дашборд Grafana | Откройте `localhost:8080/grafana/` — должен быть дашборд "Infra Lab" |
| Проверить PostgreSQL | Подключите `psql -h localhost -p 5433 -U demo -d demo`, вставьте данные и посмотрите рост connections в дашборде Grafana |

### Ограничения

- Нет HTTPS (только HTTP)
- Нет авторизации для Prometheus/Alertmanager (в dev-режиме admin/admin)
- Данные PostgreSQL только через seed.sql (небольшой набор tx)
- node_exporter собирает метрики хостового ядра (pid: host)
- Без внешней почты/Slack алерты никуда не уходят (все в UI)

### Лицензия

MIT

---

## English

### Description

`infra-lab` is an observability lab for practicing **Monitoring, Logging, and Alerting** skills. A realistic Docker Compose-based stack containing everything needed to test hypotheses:

- **Metrics collection**: node_exporter (host/VM metrics), postgres_exporter (DB metrics)
- **Storage and alerting**: Prometheus + Alertmanager
- **Visualization**: Grafana with pre-configured dashboards (provisioning) for CPU, RAM, Disk, network, containers and PostgreSQL status
- **Entry point**: nginx as reverse proxy with routes `/`, `/grafana`, `/prometheus`

### Stack

| Component | Technology |
|-----------|------------|
| Containerization | Docker 29.x / Docker Compose v2 |
| Reverse proxy | Nginx 1.27 |
| Metrics collection | Prometheus v2.55, node_exporter, postgres_exporter |
| Alerting | Alertmanager v0.27 |
| Visualization | Grafana v11 |
| Database | PostgreSQL 16 |

### Quick Start

```bash
# Clone (if not already)
git clone <url> infra-lab
cd infra-lab

# Start the stack
docker compose up -d
```

Wait 2–3 minutes for all services to come up and initialize.

### Available Services

| Service | URL | Note |
|---------|-----|------|
| Grafana | `http://localhost:8080/grafana/` | login: admin / admin |
| Prometheus | `http://localhost:8080/prometheus/` | self-monitoring UI |
| Alertmanager | `http://localhost:9093` (direct) or via nginx | UI alert routing |
| PostgreSQL | `localhost:5433` (demo/demo) | external access |

### Checking Alerts

After `docker compose up`:

1. Visit **Alertmanager** at `http://localhost:9093` — alerts should appear.
2. To test **InstanceDown**: `docker stop infra-lab-node-exporter-1` — after 30s the InstanceDown alert fires.
3. To test **HighCPUUsage**: induce CPU load and observe HighCPUUsage alert.

### Debugging Scenarios

| Goal | Scenario |
|------|----------|
| Kill node_exporter | `docker stop infra-lab-node-exporter-1` → watch → InstanceDown → Alertmanager |
| Spike CPU | Run a CPU-load container and watch HighCPUUsage |
| Check Grafana dashboard | Open `localhost:8080/grafana/` — the "Infra Lab" dashboard should appear |
| Check PostgreSQL | Connect `psql -h localhost -p 5433 -U demo -d demo`, insert data, watch Grafana show more connections |

### Limitations

- No HTTPS (HTTP only)
- No auth for Prometheus/Alertmanager (dev mode admin/admin)
- PostgreSQL data only via seed.sql (small tx set)
- node_exporter collects host-kernel metrics (pid: host)
- No external mail/Slack — alerts stay in UI

### License

MIT