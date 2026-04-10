# Aria — Personal Productivity Agent (Telegram Bot)

A personal productivity agent that manages your calendar, email, project tasks, reminders, and more through natural language via Telegram. Built with **PydanticAI**, **MCP**, and **aiogram**.

## Features

- **Google Calendar** — View events, check availability, create events (real Google Calendar API)
- **Gmail** — Search inbox, read emails, draft and send replies (real Gmail API)
- **Google Drive** — Browse, search, and read Google Docs, Sheets, and Slides
- **Linear** — List, search, create, and update issues; browse projects and track progress
- **Reminders** — Set reminders using natural language ("remind me at 3pm to call the dentist")
- **Daily Briefing** — Automated morning summary of your calendar, inbox, and Linear issues
- **Notes** — Save, search, and manage notes (SQLite, exposed via MCP server)
- **Web Search** — Real internet search via Tavily API
- **Human-in-the-Loop** — Approve/reject sensitive actions (sending emails, creating events/issues)
- **Execution Traces** — See exactly what tools the agent calls and why
- **Natural Language** — No rigid commands; interact conversationally in plain English

## Tech Stack

- Python 3.13 + uv
- PydanticAI (agent framework with tool use and approval flows)
- MCP Python SDK (Notes tool as MCP server)
- aiogram 3.x (Telegram bot)
- APScheduler (background scheduling for reminders and daily briefings)
- Gemini 2.0 Flash (default LLM, configurable to OpenAI)
- httpx (Linear GraphQL client)
- Tavily (web search)
- SQLite via aiosqlite (notes and reminders persistence)
- Google APIs (Calendar, Gmail, Drive)

## Setup

### 1. Prerequisites

- Python 3.13+ (`python --version`)
- [uv](https://docs.astral.sh/uv/) (`curl -LsSf https://astral.sh/uv/install.sh | sh`)
- A Telegram bot token (from [@BotFather](https://t.me/BotFather))
- A Gemini API key (free at [aistudio.google.com](https://aistudio.google.com/))
- A Tavily API key (free at [tavily.com](https://tavily.com/))
- A Linear API key (from Linear Settings > API > Personal API keys)
- Google Cloud project with Calendar, Gmail, and Drive APIs enabled

### 2. Install dependencies

```bash
uv sync
```

### 3. Authenticate with Google

```bash
uv run python scripts/auth_google.py
```

This opens a browser for OAuth2 consent. Grants access to Calendar, Gmail, and Drive (read-only). Creates a `token.json` file that auto-refreshes.

### 4. Configure environment

```bash
cp .env.example .env
# Edit .env with your actual keys
```

### 5. Run

```bash
uv run python -m src.main
```

Then open Telegram and message your bot!

## Bot Commands

- `/start` — Welcome message and capabilities overview
- `/clear` — Reset conversation history
- `/trace` — Toggle execution trace visibility (on/off)

## Example Interactions

**Calendar:**
> "What's on my calendar today?"

**Email with approval:**
> "Draft a reply to Sarah's last email saying I'll be 10 minutes late to lunch"

**Linear issues:**
> "Show me my in-progress Linear issues"
> "Create a Linear issue: Fix login timeout on team Engineering, priority urgent"

**Reminders:**
> "Remind me at 3pm to call the dentist"
> "What reminders do I have?"

**Notes:**
> "Save a note: meeting notes from the standup - discussed sprint planning"

**Web search:**
> "Find good sushi restaurants near Accra"

**Drive:**
> "Check my Drive files for my resume and send it over"

## Architecture

```
User (Telegram) --> aiogram bot --> PydanticAI Agent --> Tools
                                                        |-- Google Calendar (API)
                                                        |-- Gmail (API)
                                                        |-- Google Drive (API)
                                                        |-- Linear (GraphQL API)
                                                        |-- Web Search (Tavily API)
                                                        |-- Reminders (APScheduler + SQLite)
                                                        |-- Notes (MCP Server + SQLite)

                <-- APScheduler --+
                     |-- Daily Briefing (morning --> Agent --> Tools --> User)
                     |-- Reminders (scheduled time --> User)
```

The Notes tool is exposed as an **MCP server** over stdio. PydanticAI connects to it as an MCP client, discovering tools automatically via the MCP protocol. All other tools are registered directly as PydanticAI function tools.

Sensitive actions (sending emails, creating events/issues) use PydanticAI's **deferred tool requests** for human-in-the-loop approval via inline Telegram keyboards.

## Project Structure

```
src/
  main.py                 # Entrypoint
  agent/
    agent.py              # PydanticAI agent definition + AgentDeps
    system_prompt.py      # System prompt (persona, rules, output format)
    models.py             # Pydantic models
  tools/
    calendar_tool.py      # Google Calendar API integration
    email_tool.py         # Gmail API integration
    drive_tool.py         # Google Drive API integration
    linear_tool.py        # Linear GraphQL API integration
    reminder_tool.py      # Reminder management tools
    web_search_tool.py    # Tavily web search
    google_auth.py        # Google OAuth2 credential management
  mcp_server/
    notes_server.py       # MCP server for notes
    database.py           # SQLite wrapper (notes + reminders)
  scheduler/
    scheduler.py          # APScheduler wrapper, daily briefing, reminder delivery
  telegram/
    bot.py                # Bot setup, commands, lifecycle hooks
    handlers.py           # Message handling + agent invocation
    approval.py           # Human-in-the-loop approval flow
    trace_formatter.py    # Execution trace display
    session.py            # Per-user state management
scripts/
  auth_google.py          # One-time Google OAuth2 setup
```
