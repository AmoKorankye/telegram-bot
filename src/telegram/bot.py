import os

from aiogram import Bot, Dispatcher, Router
from aiogram.types import Message, ErrorEvent
from aiogram.filters import Command, CommandStart

from src.agent.agent import agent
from src.telegram.session import get_session, clear_session
from src.telegram.handlers import router as message_router
from src.telegram.approval import router as approval_router
from src.scheduler.scheduler import init_scheduler, shutdown_scheduler

router = Router(name="commands")

# Holds the active MCP server context for the bot's lifetime
_mcp_context = None


@router.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        "Hi! I'm amo-k's bot, a personal productivity assistant.\n\n"
        "I can help you with:\n"
        "- Calendar — view events, check availability, create events\n"
        "- Email — search inbox, read emails, draft replies\n"
        "- Drive — browse and read Google Drive files\n"
        "- Linear — manage issues, search projects, track progress\n"
        "- Notes — save, search, and manage notes\n"
        "- Reminders — set reminders with natural language\n"
        "- Web Search — find information online\n"
        "- Daily Briefing — automated morning summary\n\n"
        "Just tell me what you need in plain English!\n\n"
        "Commands:\n"
        "/clear — Reset conversation history\n"
        "/trace — Toggle execution trace visibility",
    )


@router.message(Command("clear"))
async def cmd_clear(message: Message):
    clear_session(message.from_user.id)
    await message.answer("Conversation cleared. Let's start fresh!")


@router.message(Command("trace"))
async def cmd_trace(message: Message):
    session = get_session(message.from_user.id)
    session.trace_enabled = not session.trace_enabled
    status = "ON" if session.trace_enabled else "OFF"
    await message.answer(f"Execution trace is now {status}")


async def start_bot():
    global _mcp_context

    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN environment variable is required")

    bot = Bot(token=token)
    dp = Dispatcher()

    # Register routers in order: commands first, then approval callbacks, then general messages
    dp.include_router(router)
    dp.include_router(approval_router)
    dp.include_router(message_router)

    @dp.startup()
    async def on_startup():
        global _mcp_context
        _mcp_context = agent.run_mcp_servers()
        await _mcp_context.__aenter__()
        print("MCP servers started")

        briefing_id = os.getenv("BRIEFING_USER_ID")
        await init_scheduler(
            bot,
            briefing_user_id=int(briefing_id) if briefing_id else None,
        )

    @dp.shutdown()
    async def on_shutdown():
        global _mcp_context
        await shutdown_scheduler()
        if _mcp_context:
            await _mcp_context.__aexit__(None, None, None)
        await bot.session.close()
        print("Bot shut down cleanly")

    @dp.error()
    async def global_error_handler(event: ErrorEvent):
        print(f"[ERROR] Unhandled exception: {event.exception!r}")
        update = event.update
        if update.message:
            await update.message.answer("⚠️ Something went wrong. Please try again.")
        elif update.callback_query:
            await update.callback_query.answer("Something went wrong.", show_alert=True)

    print("amo-k's bot is starting...")
    await dp.start_polling(bot, skip_updates=True)
