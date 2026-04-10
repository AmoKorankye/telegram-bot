import json
from mcp.server.fastmcp import FastMCP
from src.mcp_server.database import save_note, list_notes, search_notes, get_note, delete_note

mcp = FastMCP("notes")


@mcp.tool()
async def save_a_note(title: str, content: str) -> str:
    """Save a new note with a title and content.

    Args:
        title: A short descriptive title for the note
        content: The full text content of the note
    """
    result = await save_note(title, content)
    return json.dumps(result)


@mcp.tool()
async def list_all_notes(limit: int = 20) -> str:
    """List all saved notes, most recent first.

    Args:
        limit: Maximum number of notes to return (default 20)
    """
    notes = await list_notes(limit)
    if not notes:
        return "No notes found."
    return json.dumps(notes)


@mcp.tool()
async def search_my_notes(keyword: str) -> str:
    """Search notes by keyword in title or content.

    Args:
        keyword: The search term to look for in notes
    """
    notes = await search_notes(keyword)
    if not notes:
        return f"No notes found matching '{keyword}'."
    return json.dumps(notes)


@mcp.tool()
async def get_a_note(note_id: int) -> str:
    """Get the full content of a specific note by its ID.

    Args:
        note_id: The unique ID of the note to retrieve
    """
    note = await get_note(note_id)
    if note is None:
        return f"Note with ID {note_id} not found."
    return json.dumps(note)


@mcp.tool()
async def delete_a_note(note_id: int) -> str:
    """Delete a note by its ID.

    Args:
        note_id: The unique ID of the note to delete
    """
    deleted = await delete_note(note_id)
    if deleted:
        return f"Note {note_id} deleted successfully."
    return f"Note with ID {note_id} not found."


if __name__ == "__main__":
    mcp.run(transport="stdio")
