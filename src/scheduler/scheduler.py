import os
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.cron import CronTrigger

_scheduler: AsyncIOScheduler | None = None
_bot_instance = None
_briefing_user_id: int | None = None


async def init_scheduler(bot, briefing_user_id: int | None = None):
    """Initialize and start the scheduler. Called from bot startup."""
    global _scheduler, _bot_instance, _briefing_user_id
    _bot_instance = bot
    _briefing_user_id = briefing_user_id

    tz = os.getenv("TIMEZONE", "GMT")
    _scheduler = AsyncIOScheduler(timezone=tz)

    # Load persisted reminders from DB
    await _load_persisted_reminders()

    # Add daily briefing job if configured
    if _briefing_user_id:
        briefing_time = os.getenv("BRIEFING_TIME", "07:00")
        hour, minute = briefing_time.split(":")
        _scheduler.add_job(
            _send_daily_briefing,
            CronTrigger(hour=int(hour), minute=int(minute)),
            id="daily_briefing",
            replace_existing=True,
        )

    _scheduler.start()
    print(f"Scheduler started (timezone: {tz})")


async def shutdown_scheduler():
    """Gracefully shut down the scheduler."""
    global _scheduler
    if _scheduler:
        _scheduler.shutdown(wait=False)
        _scheduler = None


def add_reminder_job(reminder_id: int, user_id: int, message: str, remind_at: datetime):
    """Schedule a one-shot reminder."""
    if not _scheduler:
        return
    _scheduler.add_job(
        _send_reminder,
        DateTrigger(run_date=remind_at),
        args=[reminder_id, user_id, message],
        id=f"reminder_{reminder_id}",
        replace_existing=True,
    )


def remove_reminder_job(reminder_id: int):
    """Remove a scheduled reminder job."""
    if not _scheduler:
        return
    job_id = f"reminder_{reminder_id}"
    if _scheduler.get_job(job_id):
        _scheduler.remove_job(job_id)


async def _send_reminder(reminder_id: int, user_id: int, message: str):
    """Callback: send the reminder message to the user via Telegram."""
    from src.mcp_server.database import deactivate_reminder

    if _bot_instance:
        await _bot_instance.send_message(
            chat_id=user_id,
            text=f"Reminder:\n- {message}",
        )
    await deactivate_reminder(reminder_id)


async def _send_daily_briefing():
    """Generate and send the daily morning briefing using the PydanticAI agent."""
    if not _briefing_user_id or not _bot_instance:
        return

    from datetime import date
    from src.agent.agent import agent
    from src.agent.models import AgentDeps

    briefing_prompt = (
        f"Generate my morning briefing for today ({date.today().isoformat()}). "
        "Check my calendar for today's events, search for any unread or recent emails, "
        "and list any Linear issues assigned to me that are in progress or todo. "
        "Format it as a structured daily summary with clear sections for CALENDAR, EMAIL, and LINEAR. "
        "Only use read-only tools. Do not create, send, or modify anything."
    )

    try:
        result = await agent.run(
            briefing_prompt,
            deps=AgentDeps(user_id=_briefing_user_id),
        )
        output = str(result.output)
        if output:
            await _bot_instance.send_message(
                chat_id=_briefing_user_id,
                text=f"Good morning! Here's your daily briefing:\n\n{output}",
            )
    except Exception as e:
        await _bot_instance.send_message(
            chat_id=_briefing_user_id,
            text=f"Could not generate your daily briefing: {e}",
        )


async def _load_persisted_reminders():
    """Load all active reminders from DB and schedule them."""
    from src.mcp_server.database import get_all_active_reminders, deactivate_reminder

    reminders = await get_all_active_reminders()
    now = datetime.now()
    loaded = 0

    for r in reminders:
        remind_at = datetime.fromisoformat(r["remind_at"])
        if r.get("cron_expr"):
            # Recurring reminders not yet supported — skip
            pass
        elif remind_at > now:
            add_reminder_job(r["id"], r["user_id"], r["message"], remind_at)
            loaded += 1
        else:
            # Past-due: send immediately and deactivate
            if _bot_instance:
                await _bot_instance.send_message(
                    chat_id=r["user_id"],
                    text=f"Reminder (overdue):\n- {r['message']}",
                )
            await deactivate_reminder(r["id"])

    if loaded:
        print(f"Loaded {loaded} persisted reminder(s)")
