import os
import sys
from datetime import date

from pydantic_ai import Agent, FunctionToolset, DeferredToolRequests
from pydantic_ai.mcp import MCPServerStdio

from src.agent.models import AgentDeps
from src.agent.system_prompt import SYSTEM_PROMPT
from src.tools.calendar_tool import get_calendar_events, check_availability, create_calendar_event
from src.tools.email_tool import search_emails, read_email, draft_reply, send_email
from src.tools.web_search_tool import web_search
from src.tools.drive_tool import list_drive_files, search_drive, get_drive_file
from src.tools.reminder_tool import create_reminder, list_user_reminders, delete_reminder
from src.tools.linear_tool import (
    list_linear_issues,
    get_linear_issue,
    search_linear_issues,
    list_linear_projects,
    create_linear_issue,
    update_linear_issue_status,
)


def _get_model() -> str:
    return os.getenv("LLM_MODEL", "google-gla:gemini-2.0-flash")


def _get_system_prompt() -> str:
    return SYSTEM_PROMPT.replace("{current_date}", date.today().isoformat())


# MCP server for Notes — PydanticAI discovers tools automatically via MCP protocol
notes_mcp_server = MCPServerStdio(
    command=sys.executable,
    args=["-m", "src.mcp_server.notes_server"],
)

# Tools that do NOT need approval
safe_tools = FunctionToolset(tools=[
    get_calendar_events,
    check_availability,
    search_emails,
    read_email,
    web_search,
    list_drive_files,
    search_drive,
    get_drive_file,
    list_linear_issues,
    get_linear_issue,
    search_linear_issues,
    list_linear_projects,
    create_reminder,
    list_user_reminders,
    delete_reminder,
])

# Tools that NEED user approval before execution
approval_tools = FunctionToolset(tools=[
    send_email,
    draft_reply,
    create_calendar_event,
    create_linear_issue,
    update_linear_issue_status,
]).approval_required()

agent = Agent(
    model=_get_model(),
    system_prompt=_get_system_prompt(),
    deps_type=AgentDeps,
    toolsets=[safe_tools, approval_tools, notes_mcp_server],
    output_type=[str, DeferredToolRequests],  # type: ignore[arg-type]
)
