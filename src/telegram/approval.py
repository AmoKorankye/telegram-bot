from aiogram import Router, F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from pydantic_ai import DeferredToolRequests, DeferredToolResults, ToolApproved, ToolDenied
from pydantic_ai.messages import ToolCallPart

from src.agent.agent import agent
from src.agent.models import AgentDeps
from src.telegram.session import get_session

router = Router(name="approval")


def build_approval_keyboard(short_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Approve", callback_data=f"approve:{short_id}"),
            InlineKeyboardButton(text="❌ Reject", callback_data=f"reject:{short_id}"),
        ]
    ])


def format_tool_call_description(call: ToolCallPart) -> str:
    """Build a human-readable description of what the tool will do."""
    args = call.args if isinstance(call.args, dict) else {}
    if call.tool_name == "send_email":
        return (
            f"Send email to {args.get('to', '?')}\n"
            f"Subject: {args.get('subject', '?')}\n\n"
            f"{args.get('body', '')}"
        )
    elif call.tool_name == "draft_reply":
        return (
            f"Send reply to email {args.get('email_id', '?')}\n\n"
            f"{args.get('body', '')}"
        )
    elif call.tool_name == "create_calendar_event":
        loc = f" at {args['location']}" if args.get("location") else ""
        return (
            f"Create event '{args.get('title', '?')}' on {args.get('date', '?')} "
            f"from {args.get('start_time', '?')} to {args.get('end_time', '?')}{loc}"
        )
    elif call.tool_name == "create_linear_issue":
        return (
            f"Create Linear issue in team '{args.get('team', '?')}'\n"
            f"Title: {args.get('title', '?')}\n"
            f"Priority: {['None', 'Urgent', 'High', 'Medium', 'Low'][args.get('priority', 0)]}\n\n"
            f"{args.get('description', '')}"
        )
    elif call.tool_name == "update_linear_issue_status":
        return (
            f"Update issue {args.get('issue_id', '?')} status to '{args.get('status', '?')}'"
        )
    else:
        return f"Execute {call.tool_name} with args: {args}"


async def _resume_agent(run_id: str, tool_call_id: str, user_id: int, approved: bool) -> tuple[str, object | None]:
    """Resume the agent run with approval or denial. Returns (result_text, new_deferred_or_None)."""
    session = get_session(user_id)
    deferred_run = session.pending_deferred.pop(run_id, None)
    if not deferred_run:
        return "Action expired or already processed.", None

    # Build results for this specific tool call
    tool_results = DeferredToolResults()
    if approved:
        tool_results.approvals[tool_call_id] = ToolApproved()
    else:
        tool_results.approvals[tool_call_id] = ToolDenied(message="User rejected this action.")

    result = await agent.run(
        message_history=deferred_run.messages,
        deferred_tool_results=tool_results,
        deps=AgentDeps(user_id=user_id),
    )
    session.chat_history = result.all_messages()

    if isinstance(result.output, DeferredToolRequests):
        return "", result
    return str(result.output), None


@router.callback_query(F.data.startswith("approve:"))
async def handle_approve(callback: CallbackQuery):
    short_id = callback.data.split(":", 1)[1]
    user_id = callback.from_user.id
    session = get_session(user_id)

    mapping = session.callback_to_tool.pop(short_id, None)
    if not mapping:
        await callback.message.edit_text("Action expired or already processed.")
        await callback.answer()
        return

    run_id, tool_call_id = mapping

    await callback.message.edit_text("Approved. Executing...")
    await callback.answer("Approved!")

    try:
        output, new_deferred = await _resume_agent(run_id, tool_call_id, user_id, approved=True)
        if output:
            await callback.message.answer(output)
        if isinstance(new_deferred, DeferredToolRequests):
            # Handle recursive approval (resumed run triggered another deferred tool)
            import uuid
            from src.telegram.session import DeferredRun

            new_run_id = str(uuid.uuid4())[:8]
            session.pending_deferred[new_run_id] = DeferredRun(
                requests=new_deferred,
                messages=session.chat_history,
            )
            for call in new_deferred.approvals:
                new_short_id = str(uuid.uuid4())[:8]
                session.callback_to_tool[new_short_id] = (new_run_id, call.tool_call_id)
                description = format_tool_call_description(call)
                keyboard = build_approval_keyboard(new_short_id)
                await callback.message.answer(
                    f"Approval Required\n\n{description}",
                    reply_markup=keyboard,
                )
    except Exception as e:
        await callback.message.answer(f"Error executing action: {e}")


@router.callback_query(F.data.startswith("reject:"))
async def handle_reject(callback: CallbackQuery):
    short_id = callback.data.split(":", 1)[1]
    user_id = callback.from_user.id
    session = get_session(user_id)

    mapping = session.callback_to_tool.pop(short_id, None)
    if not mapping:
        await callback.message.edit_text("Action expired or already processed.")
        await callback.answer()
        return

    run_id, tool_call_id = mapping

    try:
        output, _ = await _resume_agent(run_id, tool_call_id, user_id, approved=False)
        await callback.message.edit_text(
            f"Rejected\n\n{output if output else 'Action cancelled.'}"
        )
    except Exception:
        await callback.message.edit_text("Rejected\n\nAction cancelled.")

    await callback.answer("Rejected.")
