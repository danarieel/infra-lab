import asyncio
import os

from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode

ALLOWED_UPDATES = [
    "message",
    "callback_query",
    "business_connection",
    "business_message",
    "edited_business_message",
    "deleted_business_messages",
]


async def main() -> None:
    bot = Bot(token=os.getenv("BOT_TOKEN", "000000:TEST"), parse_mode=ParseMode.HTML)
    dp = Dispatcher()

    # Handlers will be registered in later phases.

    await dp.start_polling(bot, allowed_updates=ALLOWED_UPDATES)


if __name__ == "__main__":
    asyncio.run(main())
