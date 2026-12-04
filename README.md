# infra-lab

[Русский](#русский) | [English](#english)

---

## Русский

### Что это

`infra-lab` — развивающаяся персональная self-hosted платформа. Сейчас репозиторий содержит начальную инфраструктурную лабораторию: мониторинг Linux/VM и PostgreSQL, сбор метрик, алертинг, визуализацию и небольшой Telegram Business bot как отдельный опциональный сервис. Долгосрочная цель — один понятный, безопасный и восстанавливаемый сервер для постоянно работающих сервисов, автоматизаций и AI-инструментов.

Направление развития: [Roadmap](docs/ROADMAP.md). Текущий состав сервисов: [Service catalog](docs/SERVICE_CATALOG.md). Базовые требования к безопасности: [Security baseline](docs/SECURITY_BASELINE.md).

Проект показывает не просто запуск контейнеров, а связку компонентов: exporters собирают метрики, Prometheus хранит их и вычисляет alert rules, Alertmanager маршрутизирует уведомления, Grafana визуализирует данные, Nginx даёт единую точку входа.

### Архитектура

```mermaid
flowchart LR
    Browser --> Nginx
    Nginx --> Grafana
    Nginx --> Prometheus
    Prometheus --> NodeExporter
    Prometheus --> PostgresExporter
    Prometheus --> Alertmanager
    PostgresExporter --> PostgreSQL
    Grafana --> Prometheus
    Grafana --> PostgreSQL
    Bot["Telegram Business bot (optional)"] --> OpenRouter
    Bot --> SQLite
```

### Состав

| Компонент | Назначение |
|---|---|
| Nginx | Reverse proxy и статическая стартовая страница |
| Prometheus | Сбор метрик и вычисление alert rules |
| Alertmanager | Группировка и маршрутизация алертов |
| Grafana | Дашборд по хосту и PostgreSQL |
| node_exporter | Метрики ОС/VM: CPU, RAM, filesystem, network |
| postgres_exporter | Метрики PostgreSQL |
| PostgreSQL | Тестовая БД с демонстрационными данными из `seed.sql` |
| tg-autoreply | Отдельный Telegram Business bot: LLM-черновики, ручное подтверждение и opt-in auto mode |
| bash-report | Bash/awk-отчёт по Nginx access.log |

Это лабораторный стенд, а не production-ready платформа. На Docker Desktop метрики node_exporter могут относиться к Linux VM Docker, а не к физической ОС. Метрики отдельных контейнеров не собираются.

### Быстрый запуск

Требуется Docker Engine с Compose plugin.

```bash
git clone https://github.com/danarieel/infra-lab.git
cd infra-lab
cp .env.example .env
```

Заполните в `.env` как минимум `POSTGRES_PASSWORD` и `GRAFANA_ADMIN_PASSWORD`. Значения в примере — placeholders, не готовые пароли.

```bash
docker compose config -q
docker compose up -d
docker compose ps
```

### Интерфейсы

| Сервис | Адрес |
|---|---|
| Стартовая страница | http://localhost:8080/ |
| Grafana | http://localhost:8080/grafana/ |
| Prometheus | http://localhost:8080/prometheus/ |
| Alertmanager | http://127.0.0.1:9093/ |
| PostgreSQL | localhost:5433 (доступ только с хоста) |

Учётные данные Grafana и PostgreSQL задаются через `.env`. Все опубликованные порты (Nginx, Alertmanager и PostgreSQL) привязаны к loopback и доступны только с локальной машины.

### Telegram bot (опционально)

Бот не запускается вместе с основным стеком. Для него нужны Telegram Business bot token, OpenRouter API key и Telegram owner ID. Заполните соответствующие `TG_AUTOREPLY_*` переменные в корневом `.env`, затем запустите:

```bash
docker compose --profile bot up -d tg-autoreply
docker compose logs -f tg-autoreply
```

В Compose dry-run включён по умолчанию: бот может готовить черновики, но не отправляет сообщения в бизнес-чаты. Для реальной отправки явно задайте `TG_AUTOREPLY_DRY_RUN=false` после проверки конфигурации. По умолчанию используется review mode: отправка требует подтверждения владельца; auto mode включается отдельно для конкретного чата. Сначала проверяйте работу на тестовых чатах; это экспериментальный персональный инструмент, а не автономный production-агент.

Персональный prompt, Telegram-экспорты, история чатов и локальная база не должны попадать в Git. В репозитории хранится только безопасный шаблон `tg-autoreply/prompts/personal.example.txt`; личный `personal.txt` создаётся локально и исключён из Git и Docker image.

Подробности: [tg-autoreply/README.md](tg-autoreply/README.md).

### bash-report

```bash
cd bash-report
./report.sh sample/access.log report.txt
```

Переменная `TOP_N` задаёт число строк в топах. Скрипт рассчитан на стандартный Nginx combined access log.

### Структура репозитория

```text
.
├── .github/workflows/       # CI validation
├── docs/                    # Roadmap, service catalog and security baseline
├── config/
│   ├── alertmanager/
│   ├── grafana/
│   ├── nginx/
│   └── prometheus/
├── tg-autoreply/            # Telegram bot
├── bash-report/             # access.log analyzer
├── docker-compose.yml
├── seed.sql
└── README.md
```

### Проверки CI

GitHub Actions проверяет Docker Compose-конфигурацию, собирает образ Telegram-бота, запускает полный базовый стек, проверяет Grafana datasources, Prometheus scrape targets и PostgreSQL metric query, затем выполняет Python-тесты, ShellCheck и тест большого access log. CI не проверяет реальные Telegram/OpenRouter API-вызовы и не заменяет эксплуатационные проверки на целевом сервере.

### Известные ограничения

- HTTP без TLS: предназначено для локальной лаборатории, не публикуйте интерфейсы напрямую в интернет.
- Образы используют явные version tags, но не закреплены по digest; плавающие major/minor tags могут со временем указывать на новые сборки.
- Нет cAdvisor: метрики отдельных контейнеров не собираются.
- На Docker Desktop node_exporter может видеть Docker VM, а не хостовую Windows/macOS систему.
- Alertmanager настроен на учебный receiver без внешних уведомлений.
- PostgreSQL seed-данные применяются только при первой инициализации пустого volume.
- Алерты репликации PostgreSQL требуют отдельной настройки репликации и не являются активным сценарием этой standalone-конфигурации.

### Лицензия

MIT

---

## English

### Overview

`infra-lab` is an evolving personal self-hosted platform. The repository currently contains its initial infrastructure lab: Linux/VM and PostgreSQL monitoring, metrics collection, alerting and visualization, plus a small optional Telegram Business bot. The long-term goal is a clear, secure and recoverable single-server platform for always-on services, automation and AI tools.

See the [roadmap](docs/ROADMAP.md), [service catalog](docs/SERVICE_CATALOG.md) and [security baseline](docs/SECURITY_BASELINE.md).

The project demonstrates a complete observability path: exporters expose metrics, Prometheus scrapes and evaluates alert rules, Alertmanager routes alerts, Grafana visualizes the data, and Nginx provides a single entry point.

### Architecture

```mermaid
flowchart LR
    Browser --> Nginx
    Nginx --> Grafana
    Nginx --> Prometheus
    Prometheus --> NodeExporter
    Prometheus --> PostgresExporter
    Prometheus --> Alertmanager
    PostgresExporter --> PostgreSQL
    Grafana --> Prometheus
    Grafana --> PostgreSQL
    Bot["Telegram Business bot (optional)"] --> OpenRouter
    Bot --> SQLite
```

### Components

| Component | Purpose |
|---|---|
| Nginx | Reverse proxy and static landing page |
| Prometheus | Metrics scraping and alert-rule evaluation |
| Alertmanager | Alert grouping and routing |
| Grafana | Host and PostgreSQL dashboards |
| node_exporter | OS/VM metrics: CPU, RAM, filesystem and network |
| postgres_exporter | PostgreSQL metrics |
| PostgreSQL | Demo database initialized from `seed.sql` |
| tg-autoreply | Optional Telegram Business bot with LLM drafts, human approval and per-chat opt-in auto mode |
| bash-report | Bash/awk report for Nginx access logs |

This is a learning lab, not a production-ready platform. With Docker Desktop, node_exporter may report metrics for the Docker Linux VM rather than the physical host. Per-container metrics are not collected.

### Quick start

Requires Docker Engine with the Compose plugin.

```bash
git clone https://github.com/danarieel/infra-lab.git
cd infra-lab
cp .env.example .env
```

Set at least `POSTGRES_PASSWORD` and `GRAFANA_ADMIN_PASSWORD` in `.env`. Example values are placeholders, not usable passwords.

```bash
docker compose config -q
docker compose up -d
docker compose ps
```

### Interfaces

| Service | Address |
|---|---|
| Landing page | http://localhost:8080/ |
| Grafana | http://localhost:8080/grafana/ |
| Prometheus | http://localhost:8080/prometheus/ |
| Alertmanager | http://127.0.0.1:9093/ |
| PostgreSQL | localhost:5433 (host-only access) |

Grafana and PostgreSQL credentials are configured through `.env`. All published ports (Nginx, Alertmanager and PostgreSQL) are bound to loopback and are accessible only from the local machine.

### Optional Telegram bot

The bot is not started with the core stack. It requires a Telegram Business bot token, an OpenRouter API key and the Telegram owner ID. Set the corresponding `TG_AUTOREPLY_*` variables in the root `.env`, then run:

```bash
docker compose --profile bot up -d tg-autoreply
docker compose logs -f tg-autoreply
```

Compose enables dry-run by default: the bot can prepare drafts but will not send messages to business chats. Set `TG_AUTOREPLY_DRY_RUN=false` explicitly only after checking the configuration. Review mode is the default: the owner must approve delivery; auto mode is enabled separately per chat. Start with test chats. This is an experimental personal tool, not an autonomous production agent.

See [tg-autoreply/README.md](tg-autoreply/README.md) for details.

### bash-report

```bash
cd bash-report
./report.sh sample/access.log report.txt
```

The `TOP_N` environment variable controls the number of entries in each ranking. The script expects the standard Nginx combined access-log format.

### Repository layout

```text
.
├── .github/workflows/       # CI validation
├── config/
│   ├── alertmanager/
│   ├── grafana/
│   ├── nginx/
│   └── prometheus/
├── tg-autoreply/            # Telegram bot
├── bash-report/             # access.log analyzer
├── docker-compose.yml
├── seed.sql
└── README.md
```

### CI checks

GitHub Actions validates Compose, builds the Telegram bot image, starts the core stack, checks Grafana datasources, Prometheus scrape targets and a PostgreSQL metric query, then runs Python tests, ShellCheck and a large access-log test. CI does not call real Telegram/OpenRouter APIs and does not replace operational checks on the target server.

### Known limitations

- HTTP only, without TLS. Intended for a local lab; do not expose the interfaces directly to the internet.
- Images use explicit version tags but are not pinned by digest; floating major/minor tags may resolve to newer builds over time.
- No cAdvisor: per-container metrics are not collected.
- On Docker Desktop, node_exporter may see the Docker VM rather than the Windows/macOS host.
- Alertmanager uses a no-op educational receiver; no external notifications are configured.
- PostgreSQL seed data is applied only when the data volume is initialized for the first time.
- PostgreSQL replication alerts require a separately configured replication setup and are not an active scenario in this standalone configuration.

### License

MIT
