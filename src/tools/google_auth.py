from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

SCOPES = [
    "https://www.googleapis.com/auth/calendar",
    "https://mail.google.com/",
    "https://www.googleapis.com/auth/drive.readonly",
]

_ROOT = Path(__file__).parent.parent.parent
TOKEN_PATH = _ROOT / "token.json"
CREDS_PATH = _ROOT / "credentials.json"


def get_credentials() -> Credentials:
    """Load credentials from token.json, refreshing if expired."""
    if not TOKEN_PATH.exists():
        raise RuntimeError(
            "token.json not found. Run `uv run python scripts/auth_google.py` once to authenticate."
        )
    creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            TOKEN_PATH.write_text(creds.to_json())
        else:
            raise RuntimeError(
                "Google credentials are invalid. Delete token.json and re-run scripts/auth_google.py."
            )
    return creds
