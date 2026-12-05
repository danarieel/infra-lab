"""Entry point for tg-autoreply."""

import argparse
import asyncio
import logging
import os
import sys

from .bot import create_bot
from .config import load_env

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ]
)

# Suppress verbose logs
logging.getLogger("aiogram").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)


async def main() -> None:
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Telegram Business auto-reply bot")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=os.getenv("DRY_RUN", "false").strip().lower() in {"1", "true", "yes", "on"},
        help="Generate drafts but never send to business chats"
    )
    args = parser.parse_args()
    
    # Load environment variables
    try:
        load_env()
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        sys.exit(1)
    
    logger.info(f"Starting tg-autoreply (dry_run={args.dry_run})")
    
    bot = await create_bot(dry_run=args.dry_run)
    
    try:
        await bot.start_polling()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
    except Exception as e:
        logger.exception(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())