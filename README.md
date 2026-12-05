# infra-lab

[Русский](#русский) | [English](#english)

---

## Русский

### О проекте

`infra-lab` — развивающаяся персональная self-hosted платформа. Сейчас репозиторий содержит базовый инфраструктурный стенд: мониторинг Linux/VM и PostgreSQL, сбор метрик, алертинг, визуализацию и небольшой Telegram Business bot как отдельный опциональный сервис.

Долгосрочная цель — один понятный, безопасный и восстанавливаемый сервер для постоянно работающих сервисов, автоматизаций и AI-инструментов. Проект развивается как реальная инфраструктура, инженерная практика и портфолио. Приоритет — надёжная основа, а не количество контейнеров.

- [Roadmap](docs/ROADMAP.md) — направление и этапы развития.
- [Service catalog](docs/SERVICE_CATALOG.md) — сервисы, зависимости и доступность.
- [Security baseline](docs/SECURITY_BASELINE.md) — базовые требования безопасности.
- [Telegram bot](tg-autoreply/README.md) — устройство и настройка бота.

### Архитектура

~~~mermaid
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
~~~

Nginx предоставляет локальную точку входа. Exporters отдают метрики, Prometheus собирает их и вычисляет alert rules, Alertmanager обрабатывает срабатывания, Grafana отображает данные.

### Компоненты

| Компонент | Назначение |
|---|---|
| Nginx | Reverse proxy и статическая стартовая страница |
| Prometheus | Сбор метрик и вычисление alert rules |
| Alertmanager | Группировка и маршрутизация алертов |
| Grafana | Дашборды по хосту и PostgreSQL |
| node_exporter | Метрики ОС/VM: CPU, RAM, filesystem и network |
| postgres_exporter | Метрики PostgreSQL |
| PostgreSQL | Тестовая БД с демонстрационными данными из `seed.sql` |
| tg-autoreply | Опциональный Telegram Business bot: LLM-черновики, ручное подтверждение и opt-in auto mode |
| bash-report | Bash/awk-отчёт по Nginx access log |

Это лабораторный стенд, а не production-ready платформа. На Docker Desktop метрики node_exporter могут относиться к Linux VM Docker, а не к физической ОС. Метрики отдельных контейнеров не собираются.

### Требования

- Docker Engine.
- Docker Compose plugin.
- Git.

Для Telegram bot дополнительно нужны Telegram Business bot token, OpenRouter API key и Telegram owner ID.

### Быстрый запуск

~~~bash
git clone https://github.com/danarieel/infra-lab.git
cd infra-lab
cp .env.example .env
~~~

Задайте уникальные значения как минимум для `POSTGRES_PASSWORD` и `GRAFANA_ADMIN_PASSWORD`. Значения в `.env.example` — placeholders, а не готовые пароли.

~~~bash
docker compose config -q
docker compose up -d
docker compose ps
~~~

### Переменные окружения

Все переменные задаются в корневом файле `.env`. Не добавляйте реальные значения в Git.

| Переменная | Назначение | Обязательность |
|---|---|---|
| `POSTGRES_PASSWORD` | Пароль PostgreSQL | Да |
| `GRAFANA_ADMIN_PASSWORD` | Пароль администратора Grafana | Да |
| `POSTGRES_USER` | Пользователь PostgreSQL | Нет, default: `demo` |
| `POSTGRES_DB` | Имя базы PostgreSQL | Нет, default: `demo` |
| `GRAFANA_ADMIN_USER` | Пользователь Grafana | Нет, default: `admin` |
| `TG_AUTOREPLY_BOT_TOKEN` | Telegram Business bot token | Только для bot |
| `TG_AUTOREPLY_OPENROUTER_API_KEY` | OpenRouter API key | Только для bot |
| `TG_AUTOREPLY_OWNER_ID` | Telegram ID владельца | Только для bot |
| `TG_AUTOREPLY_DRY_RUN` | Запрет реальной отправки сообщений | Нет, default: `true` |

### Интерфейсы

| Сервис | Адрес |
|---|---|
| Стартовая страница | http://localhost:8080/ |
| Grafana | http://localhost:8080/grafana/ |
| Prometheus | http://localhost:8080/prometheus/ |
| Alertmanager | http://127.0.0.1:9093/ |
| PostgreSQL | `localhost:5433` |

Nginx, Alertmanager и PostgreSQL опубликованы только на loopback-интерфейсе. Они доступны с локальной машины, но не предназначены для прямого доступа из LAN или интернета. Grafana и Prometheus доступны через Nginx.

### Повседневные команды

~~~bash
# Состояние сервисов
docker compose ps

# Логи всех сервисов или одного сервиса
docker compose logs -f
docker compose logs -f prometheus

# Перезапуск стека
docker compose restart

# Остановка без удаления данных
docker compose down
~~~

`docker compose down` не удаляет именованные volumes. Не используйте `docker compose down -v`, если не собираетесь осознанно удалять данные PostgreSQL, Grafana, Prometheus и бота.

### Telegram bot (опционально)

Бот не запускается вместе с основным стеком. Заполните соответствующие `TG_AUTOREPLY_*` переменные в корневом `.env`, затем запустите:

~~~bash
docker compose --profile bot up -d tg-autoreply
docker compose logs -f tg-autoreply
~~~

В Compose dry-run включён по умолчанию: бот может готовить черновики, но не отправляет сообщения в бизнес-чаты. Для реальной отправки явно задайте `TG_AUTOREPLY_DRY_RUN=false` только после проверки конфигурации.

По умолчанию используется review mode: отправка требует подтверждения владельца. Auto mode включается отдельно для конкретного чата. Начинайте с тестовых чатов: это экспериментальный персональный инструмент, а не автономный production-агент.

Персональный prompt, Telegram-экспорты, история чатов и локальная база не должны попадать в Git. В репозитории хранится только безопасный шаблон `tg-autoreply/prompts/personal.example.txt`. Личный `personal.txt` создаётся локально и исключён из Git и Docker image.

Подробности: [tg-autoreply/README.md](tg-autoreply/README.md).

### bash-report

Утилита анализирует стандартный Nginx combined access log:

~~~bash
cd bash-report
./report.sh sample/access.log report.txt
~~~

Переменная окружения `TOP_N` задаёт количество строк в рейтингах. Результат записывается в указанный выходной файл.

### Структура репозитория

~~~text
.
├── .github/workflows/       # CI validation
├── config/
│   ├── alertmanager/
│   ├── grafana/
│   ├── nginx/
│   └── prometheus/
├── docs/                    # Roadmap, catalog and security baseline
├── tg-autoreply/            # Telegram Business bot
├── bash-report/             # access.log analyzer
├── .env.example
├── docker-compose.yml
├── seed.sql
└── README.md
~~~

### CI

GitHub Actions проверяет конфигурацию Docker Compose, сканирует репозиторий на секреты, собирает образ Telegram bot и запускает smoke test основного стека. Также проверяются Grafana datasources, Prometheus targets и PostgreSQL metric query; выполняются Python tests, ShellCheck и тест большого access log.

CI не проверяет реальные Telegram/OpenRouter API-вызовы и не заменяет эксплуатационные проверки на целевом сервере.

### Известные ограничения

- HTTP без TLS: стенд предназначен для локальной лаборатории. Не публикуйте интерфейсы напрямую в интернет.
- Образы используют явные version tags, но не закреплены по digest; плавающие major/minor tags могут со временем указывать на новые сборки.
- Все основные сервисы используют одну Docker bridge network; сегментация сетей ещё не реализована.
- Нет cAdvisor: метрики отдельных контейнеров не собираются.
- На Docker Desktop node_exporter может видеть Docker VM, а не Windows/macOS host.
- Alertmanager использует учебный no-op receiver; внешние уведомления не настроены.
- Нет автоматического off-host backup и проверенной процедуры восстановления.
- PostgreSQL seed-данные применяются только при первой инициализации пустого volume.
- Алерты репликации PostgreSQL требуют отдельной настройки репликации и не являются активным сценарием standalone-конфигурации.

### Лицензия

MIT

---

## English

### Overview

`infra-lab` is an evolving personal self-hosted platform. The repository currently contains an infrastructure lab for Linux/VM and PostgreSQL monitoring, metrics collection, alerting and visualization, plus a small optional Telegram Business bot.

The long-term goal is a clear, secure and recoverable single-server platform for always-on services, automation and AI tools. The project is both real infrastructure and an engineering learning environment. The priority is a reliable foundation rather than a large number of running containers.

- [Roadmap](docs/ROADMAP.md) — direction and development phases.
- [Service catalog](docs/SERVICE_CATALOG.md) — services, dependencies and exposure.
- [Security baseline](docs/SECURITY_BASELINE.md) — baseline security requirements.
- [Telegram bot](tg-autoreply/README.md) — bot architecture and setup.

### Architecture

~~~mermaid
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
~~~

Nginx provides a local entry point. Exporters expose metrics, Prometheus scrapes them and evaluates alert rules, Alertmanager processes alerts, and Grafana visualizes the data.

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

### Requirements

- Docker Engine.
- Docker Compose plugin.
- Git.

The optional Telegram bot additionally requires a Telegram Business bot token, an OpenRouter API key and the Telegram owner ID.

### Quick start

~~~bash
git clone https://github.com/danarieel/infra-lab.git
cd infra-lab
cp .env.example .env
~~~

Set unique values for at least `POSTGRES_PASSWORD` and `GRAFANA_ADMIN_PASSWORD`. Values in `.env.example` are placeholders, not usable passwords.

~~~bash
docker compose config -q
docker compose up -d
docker compose ps
~~~

### Environment variables

All variables are configured in the root `.env` file. Never commit real values to Git.

| Variable | Purpose | Requirement |
|---|---|---|
| `POSTGRES_PASSWORD` | PostgreSQL password | Required |
| `GRAFANA_ADMIN_PASSWORD` | Grafana administrator password | Required |
| `POSTGRES_USER` | PostgreSQL user | Optional, default: `demo` |
| `POSTGRES_DB` | PostgreSQL database name | Optional, default: `demo` |
| `GRAFANA_ADMIN_USER` | Grafana user | Optional, default: `admin` |
| `TG_AUTOREPLY_BOT_TOKEN` | Telegram Business bot token | Bot only |
| `TG_AUTOREPLY_OPENROUTER_API_KEY` | OpenRouter API key | Bot only |
| `TG_AUTOREPLY_OWNER_ID` | Telegram owner ID | Bot only |
| `TG_AUTOREPLY_DRY_RUN` | Disable real message delivery | Optional, default: `true` |

### Interfaces

| Service | Address |
|---|---|
| Landing page | http://localhost:8080/ |
| Grafana | http://localhost:8080/grafana/ |
| Prometheus | http://localhost:8080/prometheus/ |
| Alertmanager | http://127.0.0.1:9093/ |
| PostgreSQL | `localhost:5433` |

Nginx, Alertmanager and PostgreSQL are published on loopback only. They are accessible from the local machine and are not intended for direct LAN or internet access. Grafana and Prometheus are available through Nginx.

### Day-to-day commands

~~~bash
# Service status
docker compose ps

# Follow all logs or a single service
docker compose logs -f
docker compose logs -f prometheus

# Restart the stack
docker compose restart

# Stop without deleting data
docker compose down
~~~

`docker compose down` preserves named volumes. Do not use `docker compose down -v` unless you intentionally want to delete PostgreSQL, Grafana, Prometheus and bot data.

### Optional Telegram bot

The bot is not started with the core stack. Set the required `TG_AUTOREPLY_*` variables in the root `.env`, then run:

~~~bash
docker compose --profile bot up -d tg-autoreply
docker compose logs -f tg-autoreply
~~~

Compose enables dry-run by default: the bot can prepare drafts but will not send messages to business chats. Set `TG_AUTOREPLY_DRY_RUN=false` explicitly only after reviewing the configuration.

Review mode is the default: the owner must approve delivery. Auto mode is enabled separately per chat. Start with test chats. This is an experimental personal tool, not an autonomous production agent.

Personal prompts, Telegram exports, chat history and the local database must stay out of Git. The repository contains only the safe `tg-autoreply/prompts/personal.example.txt` template. The local `personal.txt` file is excluded from Git and the Docker image.

See [tg-autoreply/README.md](tg-autoreply/README.md) for details.

### bash-report

The utility analyzes standard Nginx combined access logs:

~~~bash
cd bash-report
./report.sh sample/access.log report.txt
~~~

The `TOP_N` environment variable controls the number of entries in each ranking. The report is written to the specified output file.

### Repository layout

~~~text
.
├── .github/workflows/       # CI validation
├── config/
│   ├── alertmanager/
│   ├── grafana/
│   ├── nginx/
│   └── prometheus/
├── docs/                    # Roadmap, catalog and security baseline
├── tg-autoreply/            # Telegram Business bot
├── bash-report/             # access.log analyzer
├── .env.example
├── docker-compose.yml
├── seed.sql
└── README.md
~~~

### CI

GitHub Actions validates Docker Compose, scans the repository for secrets, builds the Telegram bot image and runs a smoke test of the core stack. It also checks Grafana datasources, Prometheus targets and a PostgreSQL metric query, then runs Python tests, ShellCheck and a large access-log test.

CI does not call real Telegram/OpenRouter APIs and does not replace operational checks on the target server.

### Known limitations

- HTTP only, without TLS. Intended for a local lab; do not expose the interfaces directly to the internet.
- Images use explicit version tags but are not pinned by digest; floating major/minor tags may resolve to newer builds over time.
- All core services share one Docker bridge network; service-level network segmentation is not implemented.
- No cAdvisor: per-container metrics are not collected.
- On Docker Desktop, node_exporter may see the Docker VM rather than the Windows/macOS host.
- Alertmanager uses a no-op educational receiver; external notifications are not configured.
- No automated off-host backups or tested restore procedure are available yet.
- PostgreSQL seed data is applied only when the data volume is initialized for the first time.
- PostgreSQL replication alerts require a separately configured replication setup and are not active in this standalone configuration.

### License

MIT
