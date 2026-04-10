import asyncio
import uuid

from aiogram import Router, F, Bot
from aiogram.types import Message
from aiogram.enums import ChatAction

from pydantic_ai import DeferredToolRequests

from src.agent.agent import agent
from src.agent.models import AgentDeps
from src.telegram.session import get_session, DeferredRun
from src.telegram.trace_formatter import format_trace
from src.telegram.approval import (
    build_approval_keyboard,
    format_tool_call_description,
)

router = Router(name="handlers")

MAX_MSG_LEN = 4000  # Telegram hard limit is 4096; leave headroom


async def send_long(message: Message, text: str, **kwargs):
    """Split text into chunks and send each."""
    for i in range(0, len(text), MAX_MSG_LEN):
        await message.answer(text[i : i + MAX_MSG_LEN], **kwargs)


@router.message(F.text)
async def handle_message(message: Message, bot: Bot):
    user_id = message.from_user.id
    session = get_session(user_id)
    user_text = message.text

    # Skip if it's a command (handled by bot.py)
    if user_text.startswith("/"):
        return

    # If there are stale deferred runs (user sent a new message instead of
    # clicking approve/reject), discard them so the history is clean
    if session.pending_deferred:
        session.pending_deferred.clear()
        session.callback_to_tool.clear()

    # Send initial typing indicator
    await bot.send_chat_action(chat_id=message.chat.id, action=ChatAction.TYPING)

    # Keep sending typing indicator while the agent processes
    typing_task = asyncio.create_task(_keep_typing(bot, message.chat.id))

    try:
        result = await agent.run(
            user_text,
            message_history=session.chat_history,
            deps=AgentDeps(user_id=user_id),
        )
    except Exception as e:
        await message.answer(f"Sorry, something went wrong: {e}")
        return
    finally:
        # Always cancel and cleanly await the typing task
        typing_task.cancel()
        try:
            await typing_task
        except asyncio.CancelledError:
            pass

    # Send execution trace if enabled
    if session.trace_enabled:
        trace = format_trace(result.new_messages())
        if trace:
            await send_long(message, trace)

    # Check if the agent is requesting approval for deferred tools
    if isinstance(result.output, DeferredToolRequests):
        deferred = result.output
        run_id = str(uuid.uuid4())[:8]
        deferred_run = DeferredRun(
            requests=deferred,
            messages=result.all_messages(),
        )
        session.pending_deferred[run_id] = deferred_run

        for call in deferred.approvals:
            # Use a short ID for Telegram callback_data (64 byte limit)
            short_id = str(uuid.uuid4())[:8]
            session.callback_to_tool[short_id] = (run_id, call.tool_call_id)
            description = format_tool_call_description(call)
            keyboard = build_approval_keyboard(short_id)
            await message.answer(
                f"Approval Required\n\n{description}",
                reply_markup=keyboard,
            )
    else:
        # Normal string output — safe to update chat history
        session.chat_history = result.all_messages()
        agent_output = str(result.output)
        if agent_output:
            await send_long(message, agent_output)


async def _keep_typing(bot: Bot, chat_id: int):
    """Keep sending typing indicator every 4 seconds until cancelled."""
    try:
        while True:
            await bot.send_chat_action(chat_id=chat_id, action=ChatAction.TYPING)
            await asyncio.sleep(4)
    except asyncio.CancelledError:
        pass
