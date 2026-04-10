from dataclasses import dataclass

from pydantic import BaseModel


@dataclass
class AgentDeps:
    """Dependencies injected into every agent run."""
    user_id: int


class CalendarEvent(BaseModel):
    id: str
    title: str
    date: str
    start_time: str
    end_time: str
    location: str = ""
    description: str = ""


class Email(BaseModel):
    id: str
    from_addr: str
    from_name: str
    to: str
    subject: str
    body: str
    date: str
    read: bool = False


