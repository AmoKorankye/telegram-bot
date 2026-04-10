from datetime import datetime, timezone, timedelta

from googleapiclient.discovery import build

from src.tools.google_auth import get_credentials


def _service():
    return build("calendar", "v3", credentials=get_credentials())




def get_calendar_events(date: str) -> str:
    """Get all calendar events for a specific date.

    Args:
        date: The date to check in YYYY-MM-DD format (e.g. 2026-03-09)
    """
    try:
        day_start = datetime.fromisoformat(date).replace(tzinfo=timezone.utc)
        day_end = day_start + timedelta(days=1)
        result = _service().events().list(
            calendarId="primary",
            timeMin=day_start.isoformat(),
            timeMax=day_end.isoformat(),
            singleEvents=True,
            orderBy="startTime",
        ).execute()
        events = result.get("items", [])
        if not events:
            return f"No events found for {date}."
        lines = []
        for e in events:
            start = e["start"].get("dateTime", e["start"].get("date", ""))
            end = e["end"].get("dateTime", e["end"].get("date", ""))
            start_t = start[11:16] if "T" in start else "all day"
            end_t = end[11:16] if "T" in end else ""
            location = f" @ {e['location']}" if e.get("location") else ""
            time_str = f"{start_t}-{end_t}" if end_t else start_t
            lines.append(f"- {time_str}: {e.get('summary', 'No title')}{location}")
        return f"{len(events)} event(s) on {date}:\n" + "\n".join(lines)
    except Exception as e:
        return f"Error fetching calendar events: {e}"


def check_availability(date: str, start_time: str, end_time: str) -> str:
    """Check if a time slot is available on a given date.

    Args:
        date: The date to check in YYYY-MM-DD format
        start_time: Start time in HH:MM format
        end_time: End time in HH:MM format
    """
    try:
        day_start = datetime.fromisoformat(date).replace(tzinfo=timezone.utc)
        day_end = day_start + timedelta(days=1)
        result = _service().events().list(
            calendarId="primary",
            timeMin=day_start.isoformat(),
            timeMax=day_end.isoformat(),
            singleEvents=True,
        ).execute()
        events = result.get("items", [])
        conflicts = []
        for e in events:
            e_start = e["start"].get("dateTime", "")
            e_end = e["end"].get("dateTime", "")
            if "T" in e_start and "T" in e_end:
                e_start_t = e_start[11:16]
                e_end_t = e_end[11:16]
                if e_start_t < end_time and e_end_t > start_time:
                    conflicts.append(f"{e_start_t}-{e_end_t}: {e.get('summary', 'No title')}")
        if conflicts:
            return f"Time slot {start_time}-{end_time} on {date} is NOT available. Conflicts:\n" + "\n".join(f"- {c}" for c in conflicts)
        return f"Time slot {start_time}-{end_time} on {date} is available."
    except Exception as e:
        return f"Error checking availability: {e}"


def create_calendar_event(
    title: str,
    date: str,
    start_time: str,
    end_time: str,
    location: str = "",
    description: str = "",
) -> str:
    """Create a new calendar event. Requires user approval before executing.

    Args:
        title: Title of the event
        date: Date in YYYY-MM-DD format
        start_time: Start time in HH:MM format
        end_time: End time in HH:MM format
        location: Location of the event (optional)
        description: Description of the event (optional)
    """
    event_body = {
        "summary": title,
        "location": location,
        "description": description,
        "start": {"dateTime": f"{date}T{start_time}:00", "timeZone": "UTC"},
        "end": {"dateTime": f"{date}T{end_time}:00", "timeZone": "UTC"},
    }
    try:
        _service().events().insert(calendarId="primary", body=event_body).execute()
        return f"Event '{title}' created on {date} at {start_time}."
    except Exception as e:
        return f"Failed to create event: {e}"
