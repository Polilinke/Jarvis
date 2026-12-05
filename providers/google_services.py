"""Minimal local OAuth connector for optional Google services."""
from __future__ import annotations

from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
CLIENT_FILE = DATA_DIR / "google_client_secret.json"
TOKEN_FILE = DATA_DIR / "google_token.json"

SCOPES = {
    "calendar": "https://www.googleapis.com/auth/calendar.readonly",
    "drive": "https://www.googleapis.com/auth/drive.metadata.readonly",
    "gmail": "https://www.googleapis.com/auth/gmail.metadata",
}


def connect(services: list[str]):
    """Open Google consent in the system browser and keep tokens in ignored data/."""
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError as exc:
        raise RuntimeError("Google sign-in packages are missing. Reinstall requirements.txt.") from exc
    selected = sorted(set(services) & set(SCOPES))
    if not selected:
        raise RuntimeError("Select at least one Google service.")
    scopes = [SCOPES[name] for name in selected]
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not CLIENT_FILE.is_file():
        raise FileNotFoundError(
            "Add a Google Desktop OAuth client JSON file at data/google_client_secret.json. "
            "Arcana never asks for your Google password."
        )
    creds = None
    if TOKEN_FILE.is_file():
        try:
            creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), scopes)
        except (ValueError, OSError):
            creds = None
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    if not creds or not creds.valid or not set(scopes).issubset(set(creds.scopes or [])):
        flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_FILE), scopes)
        creds = flow.run_local_server(port=0, open_browser=True)
    TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
    return creds


def get_service_data(creds, services: list[str]) -> list[str]:
    """Return a small read-only summary from the services the user selected."""
    try:
        from googleapiclient.discovery import build
    except ImportError as exc:
        raise RuntimeError("Google API packages are missing. Reinstall requirements.txt.") from exc
    lines = []
    selected = set(services)
    if "calendar" in selected:
        service = build("calendar", "v3", credentials=creds, cache_discovery=False)
        response = service.events().list(
            calendarId="primary", maxResults=5, singleEvents=True,
            orderBy="startTime", timeMin=__import__("datetime").datetime.now(
                __import__("datetime").timezone.utc
            ).isoformat(),
        ).execute()
        events = response.get("items", [])
        lines.append("Upcoming Calendar events:")
        lines.extend(f"• {event.get('summary', 'Untitled')} — {event.get('start', {}).get('dateTime', event.get('start', {}).get('date', ''))}" for event in events)
        if not events:
            lines.append("• No upcoming events.")
    if "drive" in selected:
        service = build("drive", "v3", credentials=creds, cache_discovery=False)
        response = service.files().list(
            pageSize=8, orderBy="modifiedTime desc",
            fields="files(id,name,mimeType,modifiedTime)",
        ).execute()
        lines.append("Recent Google Drive files:")
        lines.extend(f"• {item.get('name', 'Untitled')}" for item in response.get("files", []))
    if "gmail" in selected:
        service = build("gmail", "v1", credentials=creds, cache_discovery=False)
        response = service.users().messages().list(userId="me", maxResults=5).execute()
        lines.append("Recent Gmail message subjects:")
        for item in response.get("messages", []):
            message = service.users().messages().get(
                userId="me", id=item["id"], format="metadata",
                metadataHeaders=["Subject", "From", "Date"],
            ).execute()
            headers = {h["name"].lower(): h["value"] for h in message.get("payload", {}).get("headers", [])}
            lines.append(f"• {headers.get('subject', '(no subject)')} — {headers.get('from', '')}")
    return lines
