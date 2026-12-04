"""Scheduled sends handler for tg-autoreply."""

import asyncio
import logging
import time
from datetime import datetime, time as datetime_time, timedelta
from zoneinfo import ZoneInfo
from typing import Optional

from aiogram import Bot

from .config import get_config
from .database import get_db, Database
from .safety import check_reply_safety

logger = logging.getLogger(__name__)


class Scheduler:
    """Handles scheduled message sending with human-like delays."""
    
    def __init__(self, bot: Bot, business_connection_id: str, dry_run: bool = False):
        self.bot = bot
        self.business_connection_id = business_connection_id
        self.dry_run = dry_run
        self.config = get_config()
        self._running = False
        self._task: Optional[asyncio.Task] = None
    
    async def start(self) -> None:
        """Start the scheduler loop."""
        self._running = True
        self._task = asyncio.create_task(self._run_loop())
    
    async def stop(self) -> None:
        """Stop the scheduler loop."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
    
    async def _run_loop(self) -> None:
        """Main scheduler loop."""
        while self._running:
            try:
                await self._process_scheduled_sends()
                await self._cleanup_old_sends()
            except Exception as e:
                # Log error but continue
                logger.error("Scheduler error: %s", e)
            
            await asyncio.sleep(5)  # Check every 5 seconds
    
    async def _process_scheduled_sends(self) -> None:
        """Process due scheduled sends."""
        db = await get_db()
        sends = await db.get_pending_scheduled_sends()
        
        for send in sends:
            if not self._running:
                break
            
            # Defer due messages until the configured quiet-hours window ends.
            quiet_until = self._quiet_hours_end_ts()
            if quiet_until is not None:
                await db.defer_scheduled_send(send["id"], quiet_until)
                continue

            # Re-check conditions immediately before sending.
            if not await self._should_send(send):
                await db.mark_scheduled_send_failed(send["id"])
                continue
            
            # Re-validate immediately before delivery, including recovered queued sends.
            is_safe, reason = check_reply_safety(send["text"])
            if not is_safe:
                logger.warning("Scheduled message %s rejected by safety filter: %s", send["id"], reason)
                await db.mark_scheduled_send_failed(send["id"])
                continue

            # Send the message
            if self.dry_run:
                logger.info("[DRY RUN] Would send to chat %s (len=%d)", send['chat_id'], len(send['text']))
                await db.mark_scheduled_send_sent(send["id"])
            else:
                try:
                    await self.bot.send_message(
                        chat_id=send["chat_id"],
                        text=send["text"],
                        business_connection_id=self.business_connection_id
                    )
                    await db.mark_scheduled_send_sent(send["id"])
                except Exception as e:
                    logger.error("Failed to send scheduled message: %s", e)
                    await db.mark_scheduled_send_failed(send["id"])
    
    def _quiet_hours_end_ts(self) -> Optional[int]:
        """Return the next quiet-hours end timestamp, or None when sending is allowed."""
        quiet_hours = getattr(self.config, "quiet_hours", None)
        if not isinstance(quiet_hours, (list, tuple)) or len(quiet_hours) != 2:
            return None

        try:
            start = datetime_time.fromisoformat(quiet_hours[0])
            end = datetime_time.fromisoformat(quiet_hours[1])
            timezone_name = getattr(self.config, "timezone", "Europe/Vilnius")
            tz = ZoneInfo(timezone_name)
            now = datetime.now(tz)
        except (TypeError, ValueError, KeyError):
            # Fail closed: malformed quiet-hours settings must never cause an early send.
            logger.exception("Invalid timezone or quiet-hours configuration; deferring scheduled send")
            return int(time.time()) + 300

        local_time = now.time()
        if start == end:
            return None
        if start < end:
            if not start <= local_time < end:
                return None
            end_date = now.date()
        elif local_time >= start:
            end_date = now.date() + timedelta(days=1)
        elif local_time < end:
            end_date = now.date()
        else:
            return None

        quiet_end = datetime.combine(end_date, end, tzinfo=tz)
        return int(quiet_end.timestamp())

    async def _should_send(self, send: dict) -> bool:
        """Check if we should still send this message."""
        db = await get_db()
        
        # Check if paused
        paused = await db.get_state("paused")
        if paused == "1":
            return False
        
        # Check if chat is blocked
        chat = await db.get_chat(send["chat_id"])
        if chat and chat.get("blocked"):
            return False
        
        # Check if owner wrote in this chat since draft was created
        last_my_msg_ts = await db.get_last_my_message_ts(send["chat_id"])
        if last_my_msg_ts and last_my_msg_ts > send["created_ts"]:
            return False
        
        return True
    
    async def _cleanup_old_sends(self) -> None:
        """Clean up old scheduled sends."""
        db = await get_db()
        await db.cleanup_old_scheduled_sends(max_age_hours=1)


async def schedule_reply(
    bot: Bot,
    business_connection_id: str,
    chat_id: int,
    text: str,
    delay_seconds: float,
    dry_run: bool = False
) -> int:
    """Schedule a reply to be sent after a delay."""
    db = await get_db()
    send_at = int(time.time()) + delay_seconds
    return await db.schedule_send(chat_id, text, send_at, business_connection_id)