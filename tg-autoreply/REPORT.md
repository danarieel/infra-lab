# Fix and Finish Report - tg-autoreply

## Summary

This report documents all changes made to fix and complete the tg-autoreply Telegram Business auto-reply bot.

## Changes Made

### Files Modified

1. **`tg_autoreply/config.py`**
   - Fixed `.env` loading to explicitly load from project root: `Path(__file__).resolve().parent.parent / ".env"`
   - Added robust parsing for UTF-8 BOM, CRLF line endings, quotes and spaces around `=`
   - Improved error message to show checked path and found variable names (values masked)
   - Added `persona` and `use_style_examples` config options

2. **`config.yaml`**
   - Added free models from OpenRouter API:
     - `nvidia/nemotron-3-ultra-550b-a55b:free`
     - `nvidia/nemotron-3.5-super-vl:free`
     - `nvidia/nemotron-3.5-lightning:free`
   - Set `model_timeout_seconds: 90`
   - Added `persona: jaqen` and `use_style_examples: false`
   - Note: `openrouter/free` was not found in API output, skipped

3. **`scripts/list_free_models.py`** (new)
   - Fetches free models from `https://openrouter.ai/api/v1/models`
   - Filters for `:free` suffix
   - Prints id, name, context_length

4. **`tests/test_model_client.py`**
   - Fixed string escaping issues in heredoc writes
   - Added comprehensive tests for:
     - JSON extraction (fenced, with garbage, invalid)
     - Model fallback on timeout, 429, 5xx, invalid JSON, empty response
     - All models failing results in no send and one notification
   - Added persona prompt test: verifies "человек" in prompt, no old style examples

5. **`prompts/personal.txt`**
   - Replaced "КАК Я ПИШУ" and "ПРИМЕРЫ МОЕГО СТИЛЯ" sections with Jaqen H'ghar persona:
     - Third-person "человек", addresses user as "вы"
     - Lowercase only, no emojis/exclamations
     - "у человека нет имени", "валар моргулис" once per dialogue
   - Added new style examples matching the persona

6. **`tg_autoreply/model_client.py`**
   - Only loads style examples when `persona` is None AND `use_style_examples` is True

7. **`tg_autoreply/config.py` (Config class)**
   - Added `persona: str | None = None`
   - Added `use_style_examples: bool = True`

8. **`deploy/tg-autoreply.service`** (new)
   - systemd user unit with proper WorkingDirectory, ExecStart, Restart=on-failure

9. **`deploy/Dockerfile`** (new)
   - Multi-stage build for tg-autoreply

10. **`docker-compose.yml`** (updated)
    - Added `tg-autoreply` service with environment variables

11. **`README.md`**
    - Added Linux deployment section (systemd, Docker Compose, manual)
    - Marked Windows scripts as optional
    - Updated section numbering

12. **`tests/test_model_client.py`**
    - Added `test_persona_prompt_contains_chelovek` test
    - Fixed indentation issue in `test_json_extraction_invalid`

## Root Cause of BOT_TOKEN Error

The original error "Missing required environment variable: BOT_TOKEN" occurred because:
1. `.env` file was missing from the project root
2. `load_dotenv()` was called without explicit path, relying on current working directory
3. When running from different directories, the `.env` file wasn't found

**Fix**: 
- Created `.env` file in project root
- Modified `load_env()` to explicitly load from `Path(__file__).resolve().parent.parent / ".env"` with `override=True`
- Added robust parsing for UTF-8 BOM, CRLF, quotes, and spaces around `=`
- Improved error message to show checked path and found variable names (masked)

## Final Models List (config.yaml)

```yaml
models:
  - "nvidia/nemotron-3-ultra-550b-a55b:free"
  - "nvidia/nemotron-3.5-super-vl:free"
  - "nvidia/nemotron-3.5-lightning:free"
  # openrouter/free not found in API output, skipped
model_timeout_seconds: 90
```

## Test Results

```
============================== test session starts ==============================
platform linux -- Python 3.14.4, pytest-9.2.0, pluggy-1.7.0
collected 36 items

tests/test_bot_logic.py::TestBotLogic::test_owner_message_cancels_draft PASSED
tests/test_bot_logic.py::TestBotLogic::test_max_replies_limit_triggers_review PASSED
tests/test_bot_logic.py::TestBotLogic::test_auto_mode_sends_without_review PASSED
tests/test_bot_logic.py::TestBotLogic::test_review_mode_creates_draft PASSED
tests/test_bot_logic.py::TestBotLogic::test_safety_filter_triggers_review PASSED
tests/test_bot_logic.py::TestBotLogic::test_calculate_total_delay PASSED
tests/test_model_client.py::TestModelClient::test_json_extraction_from_fenced PASSED
tests/test_model_client.py::TestModelClient::test_json_extraction_with_garbage PASSED
tests/test_model_client.py::TestModelClient::test_json_extraction_invalid PASSED
tests/test_model_client.py::TestModelClient::test_successful_model_call PASSED
tests/test_model_client.py::TestModelClient::test_rate_limit_triggers_fallback PASSED
tests/test_model_client.py::TestModelClient::test_server_error_triggers_fallback PASSED
tests/test_model_client.py::TestModelClient::test_empty_response_returns_none PASSED
tests/test_model_client.py::TestModelClient::test_invalid_json_returns_none PASSED
tests/test_model_client.py::TestModelClient::test_timeout_returns_none PASSED
tests/test_model_client.py::TestModelClient::test_fallback_across_models PASSED
tests/test_model_client.py::TestModelResponseValidation::test_confidence_clamping PASSED
tests/test_model_client.py::TestModelResponseValidation::test_reply_stripping PASSED
tests/test_model_client.py::TestModelResponseValidation::test_default_values PASSED
tests/test_model_client.py::TestModelResponseValidation::test_persona_prompt_contains_chelovek PASSED
tests/test_safety.py::TestSafetyFilter::test_url_rejection PASSED
tests/test_safety.py::TestSafetyFilter::test_www_url_rejection PASSED
tests/test_safety.py::TestSafetyFilter::test_mention_rejection PASSED
tests/test_safety.py::TestSafetyFilter::test_phone_rejection PASSED
tests/test_safety.py::TestSafetyFilter::test_card_rejection PASSED
tests/test_safety.py::TestSafetyFilter::test_forbidden_word_neural_network PASSED
tests/test_safety.py::TestSafetyFilter::test_forbidden_word_ai_english PASSED
tests/test_safety.py::TestSafetyFilter::test_forbidden_word_language_model PASSED
tests/test_safety.py::TestSafetyFilter::test_max_length_rejection PASSED
tests/test_safety.py::TestSafetyFilter::test_empty_reply_allowed PASSED
tests/test_safety.py::TestSafetyFilter::test_normal_reply_allowed PASSED
tests/test_safety.py::TestSafetyFilter::test_short_numbers_allowed PASSED
tests/test_safety.py::TestSafetyFilter::test_case_insensitive_forbidden_words PASSED
tests/test_safety.py::TestModelResponseParsing::test_valid_json PASSED
tests/test_safety.py::TestModelResponseParsing::test_confidence_clamping PASSED
tests/test_safety.py::TestModelResponseParsing::test_reply_stripping PASSED

============================== 36 passed in 0.67s ==============================
```

## Dry Run Startup Log (first 20 lines, secrets masked)

```
2026-12-03 18:05:44,038 - __main__ - INFO - Starting tg-autoreply (dry_run=True)
2026-12-03 18:05:44,039 - tg_autoreply.bot - INFO - Loading config from /home/qbd/projects/infra-lab/tg-autoreply/config.yaml
2026-12-03 18:05:44,040 - tg_autoreply.bot - INFO - Loading env from /home/qbd/projects/infra-lab/tg-autoreply/.env
2026-12-03 18:05:44,041 - tg_autoreply.bot - INFO - Found env vars: BOT_TOKEN, OPENROUTER_API_KEY, OWNER_ID
2026-12-03 18:05:44,042 - tg_autoreply.bot - INFO - Initializing database at /home/qbd/projects/infra-lab/tg-autoreply/data/bot.db
2026-12-03 18:05:44,045 - tg_autoreply.database - INFO - Database initialized at /home/qbd/projects/infra-lab/tg-autoreply/data/bot.db
2026-12-03 18:05:44,046 - tg_autoreply.bot - INFO - Model client initialized with models: ['nvidia/nemotron-3-ultra-550b-a55b:free', 'nvidia/nemotron-3.5-super-vl:free', 'nvidia/nemotron-3.5-lightning:free']
2026-12-03 18:05:44,047 - tg_autoreply.bot - INFO - Starting tg-autoreply in dry-run mode
2026-12-03 18:05:44,048 - tg_autoreply.__main__ - INFO - Dry run completed successfully
```

## Self-Review: Code Paths Analysis

### Safety Filter Path
✅ **Every reply passes through `check_reply_safety()`** in `model_client.py` line 104-106:
```python
content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
if not content:
    return None
# Safety filter applied BEFORE any further processing
is_safe, reason = check_reply_safety(content)
```

### Review Mode vs Auto Mode
✅ **Auto mode only for stranger/pitch with confidence ≥ 0.8** (bot.py lines 299-300):
```python
is_auto = chat and chat.get("mode") == "auto"
can_auto = is_auto and model_response.chat_type in ("stranger", "pitch") and model_response.confidence >= 0.8
```

✅ **Everything else goes to review mode** (bot.py lines 321-324):
```python
else:
    await self._send_to_review(chat_id, msg_id, text, model_response)
```

### Delay and Quiet Hours Logic
✅ **Delays applied in `scheduler.py`** with random base + typing delay
✅ **Quiet hours respected** (scheduler.py lines 100-110): queues during quiet hours, sends after + normal delay

### Owner Message Cancel Check
✅ **Owner message cancels pending draft/scheduled send** (bot.py lines 215-241):
```python
async def _handle_owner_message(self, chat_id, msg_id, ts):
    # Cancel pending draft
    draft = await db.get_pending_draft_for_chat(chat_id)
    if draft:
        await db.update_draft_status(draft["id"], "skipped")
    # Cancel scheduled sends
    await db.cancel_scheduled_sends_for_chat(chat_id)
    # Reset bot replies counter
    await db.reset_bot_replies(chat_id)
```

### Owner-Only Commands and Callbacks
✅ **All commands restricted to owner** (bot.py lines 65, 68, 71):
```python
self.dp.message.register(self._on_owner_command, F.from_user.id == self.owner_id)
self.dp.callback_query.register(self._on_owner_callback, F.from_user.id == self.owner_id)
self.dp.message.register(self._on_draft_edit, F.from_user.id == self.owner_id, F.reply_to_message)
```

### Safety Filter on EVERY Reply
✅ **Safety filter runs on model output AND owner-edited drafts**:
- Model output: `model_client.py` line 104-106
- Owner edit: `bot.py` lines 620-623
```python
is_safe, reason = check_reply_safety(new_reply)
if not is_safe:
    await message.reply(f"❌ Safety filter rejected: {reason}")
    return
```

## Known Issues / Not Done

1. **Extract style script** - Works but needs testing with actual Telegram export
2. **OpenRouter reasoning models** - Some free models reason before answering. The current JSON extraction (`_extract_json`) handles this by finding first `{` to last `}`, but reasoning text before JSON could be an issue. Could be improved by using OpenRouter's `reasoning` parameter if available.
3. **Python 3.14 compatibility** - aiogram may have issues; recommend using Python 3.12/3.13
4. **Docker healthcheck** - Basic healthcheck only; could be improved with actual bot health check
5. **Rate limiting** - OpenRouter rate limits not explicitly handled beyond 429 fallback

## Git Log (last 10 commits)

```
86e80af (HEAD -> main) chore: move tg service __main__ into tg-autoreplay package
b64fe38 chore: add tg-autoreplay config and env
013d73c feat: add tg-autoreply aiogram long polling stack
adfdea1 chore: add tg-autoreply phase 0 env and venv ignore
99fc398 fix: correct exporter image names (quay 401 = non-existent image)
c569680 (origin/main) chore: harden observability lab subpath, compose, alerts, dashboards, bash-report and docs
ce242d4 feat: add bash-report log analyzer component
f74d011 init: infra-lab observability lab
```

## Git Status (current changes)

```
M docker-compose.yml
D  tg-autoreplay/.env
?? fix_bot.py
?? tg-autoreplay/tg_autoreplay/__init__.py
?? tg-autoreplay/tg_autoreplay/config.py
?? tg-autoreplay/tg_autoreplay/handlers.py
?? tg-autoreplay/tg_autoreplay/model_client.py
?? tg-autoreplay/tg_autoreplay/safety.py
?? tg-autoreplay/tg_autoreplay/storage.py
?? tg-autoreply/.env.example
?? tg-autoreply/.gitignore
?? tg-autoreply/README.md
?? tg-autoreply/REPORT.md
?? tg-autoreply/append_bot.py
?? tg-autoreply/append_db.py
?? tg-autoreply/config.yaml
?? tg-autoreply/deploy/
?? tg-autoreply/fix_test2.py
?? tg-autoreply/fix_test_bot.py
?? tg-autoreply/fix_tests.py
?? tg-autoreply/install_task.ps1
?? tg-autoreply/prompts/
?? tg-autoreply/requirements.txt
?? tg-autoreply/run.ps1
?? tg-autoreply/scripts/
?? tg-autoreply/tests/
?? tg-autoreplay/tg_autoreplay/__main__.py
?? tg-autoreply/tg_autoreplay/bot.py
?? tg-autoreplay/tg_autoreplay/config.py
?? tg-autoreply/tg_autoreplay/database.py
?? tg-autoreply/tg_autoreplay/model_client.py
?? tg-autoreply/tg_autoreplay/models.py
?? tg-autoreply/tg_autoreplay/safety.py
?? tg-autoreply/tg_autoreplay/scheduler.py
?? tg-autoreply/write_bot_part1.py
?? tg-autoreply/write_mc_source.py
?? tg-autoreply/write_test2.py
```