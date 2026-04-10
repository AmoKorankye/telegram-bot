from googleapiclient.discovery import build

from src.tools.google_auth import get_credentials

_GOOGLE_DOC_MIME = "application/vnd.google-apps.document"
_GOOGLE_SHEET_MIME = "application/vnd.google-apps.spreadsheet"
_GOOGLE_SLIDE_MIME = "application/vnd.google-apps.presentation"
_EXPORTABLE = {_GOOGLE_DOC_MIME, _GOOGLE_SHEET_MIME, _GOOGLE_SLIDE_MIME}


def _service():
    return build("drive", "v3", credentials=get_credentials())


def list_drive_files(limit: int = 10) -> str:
    """List recent files in Google Drive.

    Args:
        limit: Maximum number of files to return (default 10)
    """
    try:
        result = _service().files().list(
            pageSize=limit,
            fields="files(id, name, mimeType, modifiedTime)",
            orderBy="modifiedTime desc",
        ).execute()
        files = result.get("files", [])
        if not files:
            return "No files found in Google Drive."
        lines = []
        for f in files:
            mime = f.get("mimeType", "")
            kind = _mime_label(mime)
            modified = f.get("modifiedTime", "")[:10]
            lines.append(f"- [{f['id']}] {f['name']} ({kind}) — {modified}")
        return f"{len(files)} file(s) in Drive:\n" + "\n".join(lines)
    except Exception as e:
        return f"Error listing Drive files: {e}"


def search_drive(query: str) -> str:
    """Search for files in Google Drive by name or keyword.

    Args:
        query: Search term to look for in file names
    """
    try:
        result = _service().files().list(
            q=f"name contains '{query}' and trashed = false",
            pageSize=10,
            fields="files(id, name, mimeType, modifiedTime)",
            orderBy="modifiedTime desc",
        ).execute()
        files = result.get("files", [])
        if not files:
            return f"No files found matching '{query}'."
        lines = []
        for f in files:
            kind = _mime_label(f.get("mimeType", ""))
            modified = f.get("modifiedTime", "")[:10]
            lines.append(f"- [{f['id']}] {f['name']} ({kind}) — {modified}")
        return f"{len(files)} file(s) matching '{query}':\n" + "\n".join(lines)
    except Exception as e:
        return f"Error searching Drive: {e}"


def get_drive_file(file_id: str) -> str:
    """Get the content or details of a specific Google Drive file.

    For Google Docs, Sheets, and Slides this returns the text content.
    For other files it returns metadata.

    Args:
        file_id: The Google Drive file ID
    """
    try:
        svc = _service()
        meta = svc.files().get(fileId=file_id, fields="id, name, mimeType, modifiedTime, size").execute()
        mime = meta.get("mimeType", "")
        name = meta.get("name", "")

        if mime in _EXPORTABLE:
            content = svc.files().export(fileId=file_id, mimeType="text/plain").execute()
            text = content.decode("utf-8", errors="replace") if isinstance(content, bytes) else str(content)
            return f"File: {name}\n---\n{text[:3000]}" + ("\n[truncated]" if len(text) > 3000 else "")

        size = meta.get("size", "unknown")
        modified = meta.get("modifiedTime", "")[:10]
        return f"File: {name}\nType: {_mime_label(mime)}\nSize: {size} bytes\nLast modified: {modified}\n(Binary file — content cannot be displayed)"
    except Exception as e:
        return f"Error getting Drive file: {e}"


def _mime_label(mime: str) -> str:
    labels = {
        _GOOGLE_DOC_MIME: "Google Doc",
        _GOOGLE_SHEET_MIME: "Google Sheet",
        _GOOGLE_SLIDE_MIME: "Google Slides",
        "application/vnd.google-apps.folder": "Folder",
        "application/pdf": "PDF",
        "image/jpeg": "Image",
        "image/png": "Image",
    }
    return labels.get(mime, mime.split("/")[-1])
