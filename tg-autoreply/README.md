# tg-autoreply

Telegram Business bot that drafts and sends replies on my personal account to strangers.

## What it does

- Connects to your Telegram account via Business API (Bot Father bot with Business Mode enabled)
- Monitors incoming messages from strangers (friends/partner excluded in Telegram settings)
- Generates replies using LLMs via OpenRouter (free models)
- **Review mode** (default): sends draft to your DM with inline buttons [Send] [Edit] [Skip]
- **Auto mode** (per chat): automatically sends replies for `stranger`/`pitch` chats with confidence >= 0.8
- Human-like delays (random + typing simulation), quiet hours, safety filters
- Survives restarts (scheduled sends persisted in SQLite)

## Quick start

### 1. Create bot in @BotFather

1. Message @BotFather -> `/newbot`
2. Name: `My Business Bot` (or whatever)
3. Username: `my_business_bot` (must end in `bot`)
4. Copy the **BOT_TOKEN**
5. `/setbusiness` -> Enable **Business Mode**
6. `/setprivacy` -> **Disable** (so bot sees all messages)

### 2. Get your OWNER_ID

1. Message @userinfobot (or @RawDataBot)
2. Copy your numeric user ID

### 3. Configure (standalone run)

```bash
cd tg-autoreply
cp .env.example .env
# Set BOT_TOKEN, OPENROUTER_API_KEY and OWNER_ID in this file.
```

For Docker Compose, configure the root `.env` instead: use `TG_AUTOREPLY_BOT_TOKEN`, `TG_AUTOREPLY_OPENROUTER_API_KEY` and `TG_AUTOREPLY_OWNER_ID`. The Compose service maps these names to the variables expected by the application. `TG_AUTOREPLY_DRY_RUN=true` is the safe default; set it to `false` only when you intend to enable real delivery.

### Private persona prompt

The repository contains only `prompts/personal.example.txt`. Copy it to `prompts/personal.txt` and customize that local file with your own style and details. In Docker Compose, bot state is stored in the named volume `bot-data`; include that volume in backups. The private file is excluded by `.gitignore` and `.dockerignore`, and the prompts directory is mounted read-only into the container. Never commit Telegram exports, real chat histories, style examples or personal identifiers. If `personal.txt` is absent, the bot falls back to the generic example prompt.

```bash
# Edit config.yaml with your models (get free model IDs from https://openrouter.ai/models)
# models:
#   - "meta-llama/llama-3.2-3b-instruct:free"
#   - "mistralai/mistral-7b-instruct:free"
#   - "google/gemma-2-9b-it:free"
```

### 4. Connect in Telegram

1. Settings -> Telegram Business -> Chatbots
2. Add your bot (`@my_business_bot`)
3. **Important**: Start with **"Only selected chats"** (Только выбранные чаты)
4. Add 1-2 test chats
5. Later: change to **"All private chats except..."** (Все личные чаты, кроме...) and add friends/partner to exceptions

### 5. Extract your style (optional but recommended)

Export your Telegram data:
1. Telegram Desktop -> Settings -> Advanced -> Export data
2. Format: JSON, Personal chats only
3. Save as `result.json`

```bash
cd tg-autoreply
python scripts/extract_style.py result.json --me "Your Name" --exclude-ids 12345 67890
# --exclude-ids: chat IDs of friends/partner (get from export or bot logs)
```

This creates `data/style_examples.json` with up to 300 pairs.

### 6. Run

```bash
# Development (with venv)
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scriptsctivate
pip install -r requirements.txt
python -m tg_autoreply

# Dry run (generates drafts to your DM, never sends to business chats)
python -m tg_autoreply --dry-run
```

### 7. Deployment (Linux/server)

#### Option A: systemd (recommended for bare-metal)

```bash
# Install as user service
sudo cp deploy/tg-autoreply.service /etc/systemd/system/tg-autoreply@.service
sudo systemctl daemon-reload

# Enable and start for user 'qbd' (replace with your user)
sudo systemctl enable --now tg-autoreply@qbd

# Check status
systemctl status tg-autoreply@qbd

# Logs
journalctl -u tg-autoreply@qbd -f
```

The service template expects the repository at `~/projects/infra-lab/tg-autoreply`, a virtual environment at `.venv/bin/python`, and a standalone `.env` file in that directory. Adjust the paths if your checkout is elsewhere.

#### Option B: Docker Compose (recommended for infra-lab)

Add to your `.env`:
```bash
TG_AUTOREPLY_BOT_TOKEN=your_bot_token
TG_AUTOREPLY_OPENROUTER_API_KEY=your_openrouter_key
TG_AUTOREPLY_OWNER_ID=123456789
```

Then:
```bash
# From infra-lab root
docker compose --profile bot up -d tg-autoreply

# Logs
docker compose logs -f tg-autoreply
```

#### Option C: Manual (screen/tmux)

```bash
screen -S tg-autoreply
source .venv/bin/activate
python -m tg_autoreply
# Detach: Ctrl+A, D
```

### 8. Windows autostart (optional)

Run as **Administrator**:
```powershell
# Register task (doesn't start it)
.\install_task.ps1

# Or manually start now
Start-ScheduledTask -TaskName "infra-lab tg-autoreply"
```

> **Note**: The Windows scripts (`run.ps1`, `install_task.ps1`) are optional and provided for Windows users. On Linux, use systemd or Docker Compose instead.

### 9. Disconnect bot

Settings -> Telegram Business -> Chatbots -> Remove bot.

## Commands (owner only, in DM with bot)

| Command | Description |
|---------|-------------|
| `/pause` | Pause all replies |
| `/resume` | Resume replies |
| `/status` | Show status (paused, queue, drafts, errors) |
| `/block <chat_id>` | Block chat from bot |
| `/unblock <chat_id>` | Unblock chat |
| `/auto <chat_id>` | Enable auto mode for chat |
| `/review <chat_id>` | Enable review mode for chat |
| `/chats` | List recent chats with modes |
| `/help` | Show help |

## How it works

### Message flow

1. Stranger sends message -> `business_message` update
2. Bot saves to history, checks paused/blocked
3. Non-text -> notifies you in DM with type
4. Text -> calls LLM with last N messages
5. LLM returns JSON: `{reply, needs_human, chat_type, confidence, reason}`
6. Safety filter: rejects URLs, mentions, phones, cards, "AI" words, too long
7. If `needs_human` or `confidence < 0.5` or max replies reached -> DM for review
8. If auto mode + `stranger`/`pitch` + `confidence >= 0.8` -> schedule send
9. Otherwise -> DM for review

### Sending

- Delay = `random(60, 360)` + `len(reply) / 6` seconds
- Uses a scheduled delay; it does not send Telegram typing indicators
- Respects quiet hours (00:00-08:00 default); already queued sends are deferred until the window ends
- Before send: re-checks paused, blocked, owner wrote since draft
- Persisted in SQLite -> survives restarts

### Safety

Every reply checked before it reaches you or Telegram:
- No URLs
- No @mentions
- No phone-like numbers
- No card-like sequences
- No "нейросеть", "языковая модель", "ИИ", "as an AI", etc.
- Max 400 chars (configurable)

## Project structure

```
tg-autoreply/
├── .env.example          # Environment variables template
├── config.yaml           # Configuration (with defaults)
├── requirements.txt      # Python dependencies
├── prompts/
│   ├── personal.example.txt # Sanitized generic template (tracked)
│   └── personal.txt         # Private local override (gitignored)
├── data/                   # Persistent SQLite state (Docker named volume)
├── scripts/
│   └── extract_style.py  # Telegram export -> style examples
├── logs/                 # Rotating logs (gitignored)
├── tests/                # Pytest tests
└── tg_autoreply/
    ├── __main__.py       # Entry point
    ├── bot.py            # Main bot logic
    ├── config.py         # Config loading
    ├── database.py       # SQLite async layer
    ├── model_client.py   # OpenRouter client with fallback
    ├── models.py         # Pydantic models
    ├── safety.py         # Safety filter
    └── scheduler.py      # Scheduled sends handler
```

## Requirements

- Python 3.12+ (3.14 may have issues with aiogram; use 3.12/3.13 if needed)
- `aiogram>=3.10` (Business API support)
- `httpx`, `aiosqlite`, `python-dotenv`, `pydantic`, `pyyaml`

```bash
pip install -r requirements.txt
```

## Testing

```bash
pytest -v
```

Tests cover:
- Safety filter (URLs, phones, forbidden words, length)
- Model client (JSON extraction, fallback, error handling)
- Bot logic (owner cancels draft, max replies, auto/review modes)

## Configuration reference

| Key | Default | Description |
|-----|---------|-------------|
| `timezone` | Europe/Vilnius | Timezone for quiet hours |
| `quiet_hours` | ["00:00", "08:00"] | No sends during this window |
| `reply_delay_seconds` | [60, 360] | Random base delay (seconds) |
| `typing_speed_cps` | 6 | Characters per second for typing delay |
| `max_bot_replies_in_a_row` | 4 | Per chat, resets when you write |
| `review_timeout_minutes` | 30 | Draft expires after this |
| `history_messages` | 15 | Messages sent to LLM |
| `history_retention_days` | 30 | Auto-purge old messages |
| `models` | [...] | Ordered list of OpenRouter model IDs |
| `model_timeout_seconds` | 45 | Per-model timeout |
| `max_reply_chars` | 400 | Safety limit |

## Troubleshooting

**Bot doesn't receive messages**
- Check Business Mode enabled in @BotFather
- Check bot added in Telegram Business settings
- Check chat is not in exceptions (if using "All except...")

**Model errors**
- Check `OPENROUTER_API_KEY` is valid
- Check models in config.yaml exist and are free
- See `/status` for last error

**Messages not sent**
- Check `/status` for paused/queue
- Check quiet hours
- Check chat not blocked
- Check you didn't write in that chat after draft

**Python 3.14 issues**
- If `aiogram` fails: `py -3.13 -m venv .venv` (or 3.12)
- Update run.ps1 to use correct python

## License

MIT

---

## Auto-start on system boot

The infra-lab stack (including this bot) can be configured to start automatically on system boot. See the [Auto-start instructions](../AUTOSTART_INSTRUCTIONS.md) for setup details.

In short:
1. **WSL auto-start**: Configure Windows Task Scheduler to start WSL on boot (see instructions)
2. **systemd service**: The `infra-lab.service` starts `docker compose up -d` on WSL boot
3. **Bot profile**: The bot runs under the `bot` profile: `docker compose --profile bot up -d`
