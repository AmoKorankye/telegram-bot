from datetime import datetime

from pydantic_ai import RunContext

from src.agent.models import AgentDeps
from src.mcp_server.database import save_reminder, list_reminders, delete_reminder as db_delete_reminder
from src.scheduler.scheduler import add_reminder_job, remove_reminder_job


async def create_reminder(ctx: RunContext[AgentDeps], message: str, remind_at: str) -> str:
    """Create a one-time reminder. The user will receive a Telegram message at the specified time (GMT).

    Args:
        message: The reminder message text
        remind_at: When to send the reminder in ISO format (YYYY-MM-DDTHH:MM)
    """
    try:
        remind_dt = datetime.fromisoformat(remind_at)
        if remind_dt <= datetime.now():
            return "Cannot set a reminder in the past. Please provide a future date and time."

        user_id = ctx.deps.user_id
        result = await save_reminder(user_id, message, remind_at)
        add_reminder_job(result["id"], user_id, message, remind_dt)

        friendly_time = remind_dt.strftime("%A %d %B at %H:%M GMT")
        return (
            f"Reminder set:\n"
            f"- Message: {message}\n"
            f"- Time: {friendly_time}"
        )
    except ValueError:
        return "Invalid date format. Please use YYYY-MM-DDTHH:MM (e.g. 2026-04-10T15:00)."
    except Exception as e:
        return f"Error creating reminder: {e}"


async def list_user_reminders(ctx: RunContext[AgentDeps]) -> str:
    """List all active reminders for the current user."""
    try:
        user_id = ctx.deps.user_id
        reminders = await list_reminders(user_id)
        if not reminders:
            return "You have no active reminders."

        lines = ["Your reminders:"]
        for r in reminders:
            remind_dt = datetime.fromisoformat(r["remind_at"])
            time_str = remind_dt.strftime("%a %d %b %H:%M GMT")
            lines.append(f"  {r['id']}. {time_str} — {r['message']}")
        return "\n".join(lines)
    except Exception as e:
        return f"Error listing reminders: {e}"


async def delete_reminder(ctx: RunContext[AgentDeps], reminder_id: int) -> str:
    """Cancel and delete a scheduled reminder.

    Args:
        reminder_id: The ID of the reminder to delete (from list_user_reminders)
    """
    try:
        removed = await db_delete_reminder(reminder_id)
        if removed:
            remove_reminder_job(reminder_id)
            return f"Reminder {reminder_id} deleted."
        return f"Reminder {reminder_id} not found."
    except Exception as e:
        return f"Error deleting reminder: {e}"
