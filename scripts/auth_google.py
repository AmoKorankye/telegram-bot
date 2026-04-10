"""
One-time OAuth2 authentication script.

Run this once to authorise the bot to access your Google account:

    uv run python scripts/auth_google.py

A browser window will open. Sign in and grant access.
token.json will be saved to the project root and used automatically by the bot.
"""
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/calendar",
    "https://mail.google.com/",
    "https://www.googleapis.com/auth/drive.readonly",
]

ROOT = Path(__file__).parent.parent
CREDS_PATH = ROOT / "credentials.json"
TOKEN_PATH = ROOT / "token.json"


def main():
    if not CREDS_PATH.exists():
        print(f"ERROR: {CREDS_PATH} not found.")
        print("Download your OAuth2 credentials from Google Cloud Console and save as credentials.json in the project root.")
        return

    flow = InstalledAppFlow.from_client_secrets_file(str(CREDS_PATH), SCOPES)
    creds = flow.run_local_server(port=0)

    TOKEN_PATH.write_text(creds.to_json())
    print(f"Authentication successful! token.json saved to {TOKEN_PATH}")
    print("You can now start the bot with: uv run python -m src.main")


if __name__ == "__main__":
    main()
