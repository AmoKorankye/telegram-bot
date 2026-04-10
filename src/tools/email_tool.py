import base64
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from googleapiclient.discovery import build

from src.tools.google_auth import get_credentials


def _service():
    return build("gmail", "v1", credentials=get_credentials())


def _decode_body(payload: dict) -> str:
    """Recursively extract plain text body from a Gmail message payload."""
    mime_type = payload.get("mimeType", "")
    if mime_type == "text/plain":
        data = payload.get("body", {}).get("data", "")
        return base64.urlsafe_b64decode(data + "==").decode("utf-8", errors="replace") if data else ""
    if mime_type.startswith("multipart/"):
        for part in payload.get("parts", []):
            text = _decode_body(part)
            if text:
                return text
    return ""


def _header(headers: list[dict], name: str) -> str:
    return next((h["value"] for h in headers if h["name"].lower() == name.lower()), "")




def search_emails(query: str = "", from_name: str = "", limit: int = 5) -> str:
    """Search the Gmail inbox by keyword or sender name.

    Args:
        query: Keyword to search in subject and body (optional)
        from_name: Filter by sender name or email (optional)
        limit: Maximum number of results to return (default 5)
    """
    try:
        q_parts = []
        if query:
            q_parts.append(query)
        if from_name:
            q_parts.append(f"from:{from_name}")
        q = " ".join(q_parts) if q_parts else "in:inbox"
        result = _service().users().messages().list(
            userId="me", q=q, maxResults=limit
        ).execute()
        messages = result.get("messages", [])
        if not messages:
            return "No emails found matching your search."
        lines = []
        for m in messages:
            msg = _service().users().messages().get(
                userId="me", id=m["id"], format="metadata",
                metadataHeaders=["From", "Subject", "Date"]
            ).execute()
            headers = msg.get("payload", {}).get("headers", [])
            from_val = _header(headers, "From")
            subject = _header(headers, "Subject") or "(no subject)"
            date = _header(headers, "Date")[:16]
            unread = "UNREAD" in msg.get("labelIds", [])
            status = " [UNREAD]" if unread else ""
            lines.append(f"- [{m['id']}] From: {from_val} | {subject}{status} | {date}")
        return f"{len(lines)} email(s) found:\n" + "\n".join(lines)
    except Exception as e:
        return f"Error searching emails: {e}"


def read_email(email_id: str) -> str:
    """Read the full content of a specific email.

    Args:
        email_id: The Gmail message ID of the email to read
    """
    try:
        msg = _service().users().messages().get(
            userId="me", id=email_id, format="full"
        ).execute()
        headers = msg.get("payload", {}).get("headers", [])
        from_val = _header(headers, "From")
        to_val = _header(headers, "To")
        subject = _header(headers, "Subject") or "(no subject)"
        date = _header(headers, "Date")
        body = _decode_body(msg.get("payload", {})) or msg.get("snippet", "")
        # Mark as read
        _service().users().messages().modify(
            userId="me", id=email_id, body={"removeLabelIds": ["UNREAD"]}
        ).execute()
        return (
            f"From: {from_val}\n"
            f"To: {to_val}\n"
            f"Subject: {subject}\n"
            f"Date: {date}\n"
            f"---\n{body}"
        )
    except Exception as e:
        return f"Error reading email: {e}"


def draft_reply(email_id: str, body: str) -> str:
    """Reply to an email. Requires user approval before sending.

    Args:
        email_id: The Gmail message ID of the email to reply to
        body: The reply message body
    """
    try:
        msg_data = _service().users().messages().get(
            userId="me", id=email_id, format="metadata",
            metadataHeaders=["From", "Subject", "Message-ID"]
        ).execute()
        headers = msg_data.get("payload", {}).get("headers", [])
        from_val = _header(headers, "From")
        subject = _header(headers, "Subject") or ""
        message_id = _header(headers, "Message-ID")

        reply_subject = f"Re: {subject}" if not subject.startswith("Re:") else subject
        msg = MIMEMultipart()
        msg["To"] = from_val
        msg["Subject"] = reply_subject
        msg["In-Reply-To"] = message_id
        msg["References"] = message_id
        msg.attach(MIMEText(body, "plain"))
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
        _service().users().messages().send(userId="me", body={"raw": raw}).execute()
        return f"Reply sent to {from_val} with subject '{reply_subject}'."
    except Exception as e:
        return f"Failed to send reply: {e}"


def send_email(to: str, subject: str, body: str) -> str:
    """Compose and send a new email. Requires user approval before sending.

    Args:
        to: Recipient email address
        subject: Email subject line
        body: Email body text
    """
    try:
        msg = MIMEMultipart()
        msg["To"] = to
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain"))
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
        _service().users().messages().send(userId="me", body={"raw": raw}).execute()
        return f"Email sent to {to} with subject '{subject}'."
    except Exception as e:
        return f"Failed to send email: {e}"
