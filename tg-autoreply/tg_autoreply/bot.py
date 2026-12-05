"""Main bot logic for tg-autoreply."""

import asyncio
import html
import logging
import re
import random
import time
from pathlib import Path
from datetime import datetime, time as datetime_time
from zoneinfo import ZoneInfo
from typing import Optional

from aiogram import Bot, Dispatcher, F, types
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatAction, ParseMode
from aiogram.filters import Command, CommandObject
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from .config import get_config, get_env
from .database import get_db, close_db
from .model_client import get_model_client
from .safety import check_reply_safety
from .scheduler import Scheduler, schedule_reply
from .models import ModelResponse

logger = logging.getLogger(__name__)

HEARTBEAT_PATH = Path("/tmp/heartbeat")
HEARTBEAT_INTERVAL = 30  # seconds


class TgAutoreplyBot:
    """Telegram Business auto-reply bot."""
    
    def __init__(self, dry_run: bool = False):
        self.dry_run = dry_run
        self.config = get_config()
        self.env = get_env()
        self.owner_id = int(self.env["OWNER_ID"])
        self.bot_token = self.env["BOT_TOKEN"]
        
        self.bot: Optional[Bot] = None
        self.dp: Optional[Dispatcher] = None
        self.scheduler: Optional[Scheduler] = None
        self.business_connection_id: Optional[str] = None
        self._running = False
        self._background_tasks: list[asyncio.Task] = []
    
    async def initialize(self) -> None:
        """Initialize bot and dispatcher."""
        self.bot = Bot(token=self.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
        self.dp = Dispatcher()
        
        # Register handlers
        self._register_handlers()
        
        # Load business connection from state
        db = await get_db()
        self.business_connection_id = await db.get_state("business_connection_id")
        
        # Initialize scheduler
        if self.business_connection_id:
            self.scheduler = Scheduler(self.bot, self.business_connection_id, self.dry_run)
    
    def _register_handlers(self) -> None:
        """Register all event handlers."""
        # Business connection updates
        self.dp.business_connection.register(self._on_business_connection)
        
        # Business messages
        self.dp.business_message.register(self._on_business_message)
        self.dp.edited_business_message.register(self._on_edited_business_message)
        self.dp.deleted_business_messages.register(self._on_deleted_business_messages)
        
        # Owner commands (private messages)
        self.dp.message.register(self._on_owner_command, F.from_user.id == self.owner_id, Command())
        self.dp.message.register(self._on_draft_edit, F.from_user.id == self.owner_id, F.reply_to_message)
        
        # Owner callback queries (inline buttons)
        self.dp.callback_query.register(self._on_owner_callback, F.from_user.id == self.owner_id)
            
    async def start_polling(self) -> None:
        """Start long polling."""
        if not self.dp:
            await self.initialize()
        
        self._running = True
        
        # Start scheduler if we have a business connection
        if self.scheduler:
            await self.scheduler.start()
        
        # Track background tasks so shutdown can cancel and await them cleanly.
        self._background_tasks = [
            asyncio.create_task(self._draft_expiration_loop(), name="draft-expiration"),
            asyncio.create_task(self._heartbeat_loop(), name="heartbeat"),
        ]

        # Start polling with required allowed_updates
        allowed_updates = [
            "message",
            "callback_query",
            "business_connection",
            "business_message",
            "edited_business_message",
            "deleted_business_messages",
        ]
        
        try:
            await self.dp.start_polling(
                self.bot,
                allowed_updates=allowed_updates,
                handle_signals=False
            )
        finally:
            await self.shutdown()
    
    async def _heartbeat_loop(self) -> None:
        """Touch /tmp/heartbeat every 30 seconds for healthcheck."""
        while self._running:
            try:
                HEARTBEAT_PATH.touch()
            except Exception:
                pass
            await asyncio.sleep(HEARTBEAT_INTERVAL)

    async def shutdown(self) -> None:
        """Shutdown bot gracefully."""
        self._running = False

        for task in self._background_tasks:
            task.cancel()
        if self._background_tasks:
            await asyncio.gather(*self._background_tasks, return_exceptions=True)
            self._background_tasks.clear()
        
        if self.scheduler:
            await self.scheduler.stop()
        
        if self.bot:
            await self.bot.session.close()
        
        await close_db()
    
    # --- Business Connection Handlers ---
    
    async def _on_business_connection(self, connection: types.BusinessConnection) -> None:
        """Handle business connection updates."""
        db = await get_db()
        
        if connection.user.id != self.owner_id:
            # Not our connection, ignore
            return
        
        if connection.is_enabled and connection.can_reply:
            # Save connection info
            self.business_connection_id = connection.id
            await db.set_state("business_connection_id", connection.id)
            
            # Initialize scheduler if not already done
            if self.scheduler is None:
                self.scheduler = Scheduler(self.bot, connection.id, self.dry_run)
                await self.scheduler.start()
            
            # Notify owner
            await self._notify_owner(
                f"✅ Business connection established\n"
                f"ID: <code>{connection.id}</code>\n"
                f"Can reply: {connection.can_reply}"
            )
        else:
            # Connection removed or cannot reply
            old_id = self.business_connection_id
            self.business_connection_id = None
            await db.set_state("business_connection_id", "")
            
            if self.scheduler:
                await self.scheduler.stop()
                self.scheduler = None
            
            await self._notify_owner(
                f"❌ Business connection lost\n"
                f"ID: <code>{old_id}</code>\n"
                f"Enabled: {connection.is_enabled}, Can reply: {connection.can_reply}"
            )
    
    # --- Business Message Handlers ---
    
    async def _on_business_message(self, message: types.Message) -> None:
        """Handle incoming business messages."""
        if not self.business_connection_id:
            return
        
        chat_id = message.chat.id
        msg_id = message.message_id
        from_me = message.from_user.id == self.owner_id
        text = message.text or message.caption
        ts = int(message.date.timestamp())
        
        db = await get_db()
        
        # Save message to history
        await db.save_message(chat_id, msg_id, from_me, text, ts)
        
        # Upsert chat info
        await db.upsert_chat(chat_id, message.chat.title, message.chat.username)
        
        if from_me:
            # Owner wrote - cancel pending draft/scheduled send, reset counter
            await self._handle_owner_message(chat_id, msg_id, ts)
            return
        
        # Check if paused
        paused = await db.get_state("paused")
        if paused == "1":
            return
        
        # Check if chat is blocked
        chat = await db.get_chat(chat_id)
        if chat and chat.get("blocked"):
            return
        
        # Check if message has text
        if not text:
            await self._notify_non_text_message(message)
            return
        
        # Get history and generate reply
        history = await db.get_history(chat_id, self.config.history_messages)
        await self._process_incoming_message(chat_id, msg_id, text, history)
    
    async def _on_edited_business_message(self, message: types.Message) -> None:
        """Handle edited business messages."""
        # Treat as new message for simplicity
        await self._on_business_message(message)
    
    async def _on_deleted_business_messages(self, event: types.BusinessMessagesDeleted) -> None:
        """Handle deleted business messages."""
        # Could clean up drafts for deleted messages, but not required
        pass
    
    async def _handle_owner_message(self, chat_id: int, msg_id: int, ts: int) -> None:
        """Handle message from owner - cancel drafts and reset counter."""
        db = await get_db()
        
        # Cancel pending draft for this chat
        draft = await db.get_pending_draft_for_chat(chat_id)
        if draft:
            await db.update_draft_status(draft["id"], "skipped")
            # Edit DM message to show it was cancelled
            if draft.get("dm_msg_id"):
                try:
                    await self.bot.edit_message_text(
                        chat_id=self.owner_id,
                        message_id=draft["dm_msg_id"],
                        text=f"⏭ <b>Draft cancelled</b> (you wrote in this chat)\n\n"
                             f"Chat: {html.escape(str(draft.get('chat_title', 'Unknown')))}\n"
                             f"Reply: <i>{html.escape(draft['reply'])}</i>",
                        parse_mode=ParseMode.HTML
                    )
                except Exception:
                    pass
        
        # Cancel scheduled sends
        await db.cancel_scheduled_sends_for_chat(chat_id)
        
        # Reset bot replies counter
        await db.reset_bot_replies(chat_id)
    
    async def _process_incoming_message(
        self,
        chat_id: int,
        msg_id: int,
        text: str,
        history: list[dict]
    ) -> None:
        """Process incoming message and generate reply."""
        db = await get_db()
        model_client = await get_model_client()
        
        model_response = await model_client.generate_reply(chat_id, history, text)
        
        if model_response is None:
            await self._notify_owner(
                f"⚠️ Model error for chat {chat_id}\n"
                f"Message: {text[:100]}",
                chat_id=chat_id
            )
            return
        
        is_safe, reason = check_reply_safety(model_response.reply)
        if not is_safe:
            model_response.needs_human = True
            model_response.reason = f"safety filter: {reason}"
        
        chat = await db.get_chat(chat_id)
        bot_replies_in_a_row = chat.get("bot_replies_in_a_row", 0) if chat else 0
        
        if (model_response.needs_human 
            or model_response.confidence < 0.5 
            or not model_response.reply.strip()
            or bot_replies_in_a_row >= self.config.max_bot_replies_in_a_row):
            
            if bot_replies_in_a_row >= self.config.max_bot_replies_in_a_row:
                model_response.reason = f"max bot replies in a row ({self.config.max_bot_replies_in_a_row})"
                if not await db.get_state(f"max_replies_notified_{chat_id}"):
                    await db.set_state(f"max_replies_notified_{chat_id}", "1")
                    await self._notify_owner(
                        f"🤐 Max bot replies in a row reached for chat {chat_id}\n"
                        f"Message: {text[:100]}",
                        chat_id=chat_id
                    )
            else:
                await self._notify_owner(
                    f"🤔 Needs human review\n"
                    f"Chat: {chat_id}\n"
                    f"Type: {model_response.chat_type}\n"
                    f"Confidence: {model_response.confidence:.2f}\n"
                    f"Reason: {html.escape(str(model_response.reason))}\n\n"
                    f"Message: {html.escape(text)}\n\n"
                    f"Proposed reply: {html.escape(model_response.reply or '(empty)')}",
                    chat_id=chat_id
                )
            return
        
        is_auto = chat and chat.get("mode") == "auto"
        requires_human_review = self._is_job_related(text) or self._is_quiet_hours()
        can_auto = (
            is_auto
            and not requires_human_review
            and model_response.chat_type in ("stranger", "pitch")
            and model_response.confidence >= 0.8
        )
        
        if can_auto:
            delay = self._calculate_total_delay(model_response.reply)
            await schedule_reply(
                self.bot,
                self.business_connection_id,
                chat_id,
                model_response.reply,
                delay,
                self.dry_run
            )
            await db.increment_bot_replies(chat_id)
            await self._notify_owner(
                f"🤖 Auto-sent (chat {chat_id})\n"
                f"Type: {model_response.chat_type}\n"
                f"Confidence: {model_response.confidence:.2f}\n"
                f"Delay: {delay:.0f}s\n\n"
                f"Reply: {html.escape(model_response.reply)}",
                chat_id=chat_id
            )
        else:
            await self._send_to_review(
                chat_id, msg_id, text, model_response
            )
    
    @staticmethod
    def _is_job_related(text: str) -> bool:
        """Keep recruitment and job-offer conversations out of automatic sending."""
        if re.search(r"\b(?:hr|offer|interview|vacancy|recruiter|resume|cv)\b", text, re.IGNORECASE):
            return True
        lowered = text.casefold()
        return any(marker in lowered for marker in (
            "ваканси", "собеседован", "резюме", "рекрутер", "оффер", "позици"
        ))

    def _is_quiet_hours(self) -> bool:
        """Return whether local time is inside the configured quiet-hours window."""
        quiet_hours = getattr(self.config, "quiet_hours", None)
        if not isinstance(quiet_hours, (list, tuple)) or len(quiet_hours) != 2:
            return False

        timezone_name = getattr(self.config, "timezone", "Europe/Vilnius")
        if not isinstance(timezone_name, str):
            timezone_name = "Europe/Vilnius"

        try:
            start = datetime_time.fromisoformat(quiet_hours[0])
            end = datetime_time.fromisoformat(quiet_hours[1])
            local_time = datetime.now(ZoneInfo(timezone_name)).time()
        except (TypeError, ValueError, KeyError):
            logger.exception("Invalid timezone or quiet-hours configuration; disabling automatic replies")
            return True

        if start <= end:
            return start <= local_time < end
        return local_time >= start or local_time < end
    def _calculate_total_delay(self, reply: str) -> float:
        base_delay = random.uniform(*self.config.reply_delay_seconds)
        typing_delay = len(reply) / self.config.typing_speed_cps
        return base_delay + typing_delay
    
    async def _send_to_review(
        self,
        chat_id: int,
        in_msg_id: int,
        incoming_text: str,
        model_response: ModelResponse
    ) -> None:
        db = await get_db()
        draft_id = await db.create_draft(chat_id, in_msg_id, model_response.reply)
        
        builder = InlineKeyboardBuilder()
        builder.button(text="✅ Send", callback_data=f"draft_send:{draft_id}")
        builder.button(text="✏️ Edit", callback_data=f"draft_edit:{draft_id}")
        builder.button(text="⏭ Skip", callback_data=f"draft_skip:{draft_id}")
        builder.adjust(3)
        
        chat = await db.get_chat(chat_id)
        chat_title = chat.get("title") or chat.get("username") or str(chat_id) if chat else str(chat_id)
        
        sent_msg = await self.bot.send_message(
            chat_id=self.owner_id,
            text=(
                f"📝 <b>Draft for review</b>\n\n"
                f"Chat: {html.escape(str(chat_title))} (<code>{chat_id}</code>)\n"
                f"Type: {model_response.chat_type}\n"
                f"Confidence: {model_response.confidence:.2f}\n"
                f"Reason: {html.escape(str(model_response.reason))}\n\n"
                f"Incoming: {html.escape(incoming_text)}\n\n"
                f"Proposed reply:\n<blockquote>{html.escape(model_response.reply)}</blockquote>"
            ),
            parse_mode=ParseMode.HTML,
            reply_markup=builder.as_markup()
        )
        
        await db.update_draft_dm_msg_id(draft_id, sent_msg.message_id)
    
    async def _notify_non_text_message(self, message: types.Message) -> None:
        msg_type = "unknown"
        if message.photo:
            msg_type = "photo"
        elif message.voice:
            msg_type = "voice"
        elif message.video_note:
            msg_type = "video note"
        elif message.sticker:
            msg_type = "sticker"
        elif message.document:
            msg_type = "document"
        elif message.video:
            msg_type = "video"
        elif message.audio:
            msg_type = "audio"
        
        chat = message.chat
        chat_title = chat.title or chat.username or str(chat.id)
        
        await self._notify_owner(
            f"📎 Non-text message in chat {html.escape(str(chat_title))} (<code>{chat.id}</code>)\n"
            f"Type: {msg_type}",
            chat_id=chat.id
        )
    
    async def _notify_owner(self, text: str, chat_id: int = None, draft_data: dict = None) -> None:
        try:
            await self.bot.send_message(
                chat_id=self.owner_id,
                text=text,
                parse_mode=ParseMode.HTML
            )
        except Exception as e:
            logger.error("Failed to notify owner: %s", e)
    
    async def _draft_expiration_loop(self) -> None:
        while self._running:
            try:
                await self._expire_old_drafts()
            except Exception as e:
                logger.error("Draft expiration error: %s", e)
            await asyncio.sleep(60)
    
    async def _expire_old_drafts(self) -> None:
        db = await get_db()
        expired_ids = await db.expire_old_drafts(self.config.review_timeout_minutes)
        
        for draft_id in expired_ids:
            draft = await db.get_draft(draft_id)
            if draft and draft.get("dm_msg_id"):
                try:
                    await self.bot.edit_message_text(
                        chat_id=self.owner_id,
                        message_id=draft["dm_msg_id"],
                        text=f"⏰ <b>Draft expired</b> (no action within {self.config.review_timeout_minutes} min)\n\n"
                             f"Reply: <i>{html.escape(draft['reply'])}</i>",
                        parse_mode=ParseMode.HTML
                    )
                except Exception:
                    pass
    # --- Owner Command Handlers ---
    
    async def _on_owner_command(self, message: types.Message) -> None:
        text = message.text or ""
        parts = text.split(maxsplit=1)
        cmd = parts[0].lower()
        arg = parts[1] if len(parts) > 1 else ""
        
        db = await get_db()
        
        if cmd == "/pause":
            await db.set_state("paused", "1")
            await message.reply("⏸ Bot paused")
        
        elif cmd == "/resume":
            await db.set_state("paused", "0")
            await message.reply("▶️ Bot resumed")
        
        elif cmd == "/status":
            await self._show_status(message)
        
        elif cmd == "/block":
            await self._handle_block(message, arg, True)
        
        elif cmd == "/unblock":
            await self._handle_block(message, arg, False)
        
        elif cmd == "/auto":
            await self._handle_auto_review(message, arg, True)
        
        elif cmd == "/review":
            await self._handle_auto_review(message, arg, False)
        
        elif cmd == "/chats":
            await self._show_chats(message)
        
        elif cmd == "/help":
            await self._show_help(message)

    async def _show_status(self, message: types.Message) -> None:
        db = await get_db()
        paused = await db.get_state("paused") == "1"
        drafts = await db.fetchall("SELECT COUNT(*) as cnt FROM drafts WHERE status = 'pending'")
        drafts_count = drafts[0]["cnt"] if drafts else 0
        sends = await db.fetchall("SELECT COUNT(*) as cnt FROM scheduled_sends WHERE status = 'pending'")
        sends_count = sends[0]["cnt"] if sends else 0
        last_error = await db.get_state("last_model_error") or "none"
        
        await message.reply(
            f"📊 <b>Bot Status</b>\n\n"
            f"Paused: {'Yes' if paused else 'No'}\n"
            f"Business connection: {'✅' if self.business_connection_id else '❌'}\n"
            f"Drafts waiting: {drafts_count}\n"
            f"Scheduled sends: {sends_count}\n"
            f"Last model error: {last_error}\n"
            f"Dry run: {'Yes' if self.dry_run else 'No'}",
            parse_mode=ParseMode.HTML
        )
    
    async def _handle_block(self, message: types.Message, arg: str, block: bool) -> None:
        if not arg:
            await message.reply("Usage: /block <chat_id> or /unblock <chat_id>")
            return
        try:
            chat_id = int(arg)
        except ValueError:
            await message.reply("Invalid chat ID")
            return
        db = await get_db()
        await db.set_chat_blocked(chat_id, block)
        if block:
            draft = await db.get_pending_draft_for_chat(chat_id)
            if draft:
                await db.update_draft_status(draft["id"], "skipped")
            await db.cancel_scheduled_sends_for_chat(chat_id)
        await message.reply(f"{'🚫 Blocked' if block else '✅ Unblocked'} chat {chat_id}")
    
    async def _handle_auto_review(self, message: types.Message, arg: str, auto: bool) -> None:
        if not arg:
            await message.reply("Usage: /auto <chat_id> or /review <chat_id>")
            return
        try:
            chat_id = int(arg)
        except ValueError:
            await message.reply("Invalid chat ID")
            return
        db = await get_db()
        await db.set_chat_mode(chat_id, "auto" if auto else "review")
        await db.set_state(f"max_replies_notified_{chat_id}", "0")
        await message.reply(f"{'🤖 Auto' if auto else '👁 Review'} mode enabled for chat {chat_id}")
    
    async def _show_chats(self, message: types.Message) -> None:
        db = await get_db()
        chats = await db.get_recent_chats(20)
        if not chats:
            await message.reply("No chats yet")
            return
        lines = ["📋 <b>Recent chats:</b>\n"]
        for chat in chats:
            mode_emoji = "🤖" if chat["mode"] == "auto" else "👁"
            blocked_emoji = "🚫" if chat["blocked"] else ""
            title = chat["title"] or chat["username"] or "Unknown"
            lines.append(
                f"{mode_emoji} {blocked_emoji} <code>{chat['chat_id']}</code> — {html.escape(str(title))} "
                f"(mode: {chat['mode']}, replies: {chat['bot_replies_in_a_row']})"
            )
        await message.reply("\n".join(lines), parse_mode=ParseMode.HTML)
    
    async def _show_help(self, message: types.Message) -> None:
        help_text = (
            "🤖 <b>TG Autoreply Bot Commands</b>\n\n"
            "/pause — Pause bot (no replies)\n"
            "/resume — Resume bot\n"
            "/status — Show bot status\n"
            "/block <chat_id> — Block chat\n"
            "/unblock <chat_id> — Unblock chat\n"
            "/auto <chat_id> — Enable auto mode for chat\n"
            "/review <chat_id> — Enable review mode for chat\n"
            "/chats — List recent chats\n"
            "/help — Show this help\n\n"
            "Inline buttons on draft messages:\n"
            "✅ Send — Schedule reply\n"
            "✏️ Edit — Reply with new text, then send\n"
            "⏭ Skip — Discard draft"
        )
        await message.reply(help_text, parse_mode=ParseMode.HTML)

    # --- Callback Query Handlers ---
    
    async def _on_owner_callback(self, callback: types.CallbackQuery) -> None:
        data = callback.data or ""
        if data.startswith("draft_send:"):
            await self._handle_draft_send(callback, data)
        elif data.startswith("draft_edit:"):
            await self._handle_draft_edit(callback, data)
        elif data.startswith("draft_skip:"):
            await self._handle_draft_skip(callback, data)
        await callback.answer()
    
    async def _handle_draft_send(self, callback: types.CallbackQuery, data: str) -> None:
        draft_id = int(data.split(":")[1])
        db = await get_db()
        draft = await db.get_draft(draft_id)
        if not draft or draft["status"] != "pending":
            await callback.message.edit_text("❌ Draft no longer available")
            return
        delay = self._calculate_total_delay(draft["reply"])
        await schedule_reply(
            self.bot,
            self.business_connection_id,
            draft["chat_id"],
            draft["reply"],
            delay,
            self.dry_run
        )
        await db.update_draft_status(draft_id, "sent")
        await db.increment_bot_replies(draft["chat_id"])
        await callback.message.edit_text(
            f"✅ <b>Draft sent</b> (will be delivered in {delay:.0f}s)\n\n"
            f"Reply: <blockquote>{html.escape(draft['reply'])}</blockquote>",
            parse_mode=ParseMode.HTML
        )
    
    async def _handle_draft_edit(self, callback: types.CallbackQuery, data: str) -> None:
        draft_id = int(data.split(":")[1])
        db = await get_db()
        draft = await db.get_draft(draft_id)
        if not draft or draft["status"] != "pending":
            await callback.message.edit_text("❌ Draft no longer available")
            return
        await callback.message.edit_text(
            f"✏️ <b>Edit draft</b> — reply to this message with new text\n\n"
            f"Current: <blockquote>{html.escape(draft['reply'])}</blockquote>",
            parse_mode=ParseMode.HTML
        )
        await db.set_state(f"editing_draft_{callback.message.message_id}", str(draft_id))
    
    async def _on_draft_edit(self, message: types.Message) -> None:
        if not message.reply_to_message:
            return
        db = await get_db()
        draft_id_str = await db.get_state(f"editing_draft_{message.reply_to_message.message_id}")
        if not draft_id_str:
            return
        draft_id = int(draft_id_str)
        draft = await db.get_draft(draft_id)
        if not draft or draft["status"] != "pending":
            return
        new_reply = message.text or message.caption or ""
        if not new_reply:
            await message.reply("Empty reply, draft not updated")
            return
        is_safe, reason = check_reply_safety(new_reply)
        if not is_safe:
            await message.reply(f"❌ Safety filter rejected: {reason}")
            return
        await db.update_draft_reply(draft_id, new_reply)
        await db.set_state(f"editing_draft_{message.reply_to_message.message_id}", "")
        builder = InlineKeyboardBuilder()
        builder.button(text="✅ Send", callback_data=f"draft_send:{draft_id}")
        builder.button(text="✏️ Edit", callback_data=f"draft_edit:{draft_id}")
        builder.button(text="⏭ Skip", callback_data=f"draft_skip:{draft_id}")
        builder.adjust(3)
        await message.reply_to_message.edit_text(
            f"✏️ <b>Draft edited</b>\n\n"
            f"New reply: <blockquote>{html.escape(new_reply)}</blockquote>",
            parse_mode=ParseMode.HTML,
            reply_markup=builder.as_markup()
        )
        await message.delete()
    
    async def _handle_draft_skip(self, callback: types.CallbackQuery, data: str) -> None:
        draft_id = int(data.split(":")[1])
        db = await get_db()
        await db.update_draft_status(draft_id, "skipped")
        await callback.message.edit_text("⏭ <b>Draft skipped</b>", parse_mode=ParseMode.HTML)


async def create_bot(dry_run: bool = False) -> TgAutoreplyBot:
    bot = TgAutoreplyBot(dry_run=dry_run)
    await bot.initialize()
    return bot
