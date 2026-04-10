import re

from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    ToolCallPart,
    ToolReturnPart,
    TextPart,
)


def _friendly_tool_call(part: ToolCallPart) -> str:
    """Turn a raw tool call into a short, human-readable sentence."""
    args = part.args if isinstance(part.args, dict) else {}
    name = part.tool_name

    if name == "search_emails":
        target = args.get("from_name") or args.get("query") or "inbox"
        return f"Searching emails for \"{target}\""
    if name == "read_email":
        return "Reading email"
    if name == "draft_reply":
        return "Drafting a reply"
    if name == "send_email":
        to = args.get("to", "?")
        return f"Sending email to {to}"
    if name == "get_calendar_events":
        return f"Checking calendar for {args.get('date', '?')}"
    if name == "check_availability":
        return f"Checking availability on {args.get('date', '?')} {args.get('start_time', '')}-{args.get('end_time', '')}"
    if name == "create_calendar_event":
        return f"Creating event \"{args.get('title', '?')}\""
    if name == "web_search":
        return f"Searching the web for \"{args.get('query', '?')}\""
    if name == "list_drive_files":
        return "Listing Drive files"
    if name == "search_drive":
        return f"Searching Drive for \"{args.get('query', '?')}\""
    if name == "get_drive_file":
        return "Reading a Drive file"
    # Linear tools
    if name == "list_linear_issues":
        filters = []
        if args.get("team"):
            filters.append(f"team={args['team']}")
        if args.get("status"):
            filters.append(f"status={args['status']}")
        if args.get("assignee"):
            filters.append(f"assignee={args['assignee']}")
        filter_str = f" ({', '.join(filters)})" if filters else ""
        return f"Listing Linear issues{filter_str}"
    if name == "get_linear_issue":
        return f"Getting Linear issue {args.get('issue_id', '?')}"
    if name == "search_linear_issues":
        return f"Searching Linear for \"{args.get('query', '?')}\""
    if name == "list_linear_projects":
        return "Listing Linear projects"
    if name == "create_linear_issue":
        return f"Creating Linear issue \"{args.get('title', '?')}\""
    if name == "update_linear_issue_status":
        return f"Updating issue {args.get('issue_id', '?')} to {args.get('status', '?')}"
    # Reminder tools
    if name == "create_reminder":
        return f"Setting reminder for {args.get('remind_at', '?')}: {args.get('message', '?')[:50]}"
    if name == "list_user_reminders":
        return "Listing your reminders"
    if name == "delete_reminder":
        return f"Deleting reminder {args.get('reminder_id', '?')}"
    # MCP notes tools
    if "note" in name.lower():
        return name.replace("_", " ").capitalize()

    # Fallback
    return name.replace("_", " ").capitalize()


def _friendly_result(content: str) -> str:
    """Shorten and clean up a tool result for display."""
    # Strip internal email IDs like [19cd36696fe40455]
    content = re.sub(r"\[([a-f0-9]{10,})\]\s*", "", content)
    # Truncate
    if len(content) > 150:
        content = content[:147] + "..."
    return content


def format_trace(messages: list[ModelMessage]) -> str | None:
    """Format tool calls and results as a friendly plain-text trace."""
    trace_lines = []
    step = 0

    for msg in messages:
        if isinstance(msg, ModelResponse):
            for part in msg.parts:
                if isinstance(part, ToolCallPart):
                    step += 1
                    trace_lines.append(f"{step}. {_friendly_tool_call(part)}")
        elif isinstance(msg, ModelRequest):
            for part in msg.parts:
                if isinstance(part, ToolReturnPart):
                    result = _friendly_result(str(part.content))
                    trace_lines.append(f"   -> {result}")

    if not trace_lines:
        return None

    return "\n".join(trace_lines)
