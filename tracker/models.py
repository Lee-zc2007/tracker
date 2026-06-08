from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from typing import Any
import uuid


DATE_FORMAT = "%Y-%m-%d"
PRIORITIES = ("low", "medium", "high", "urgent")
STATUSES = ("todo", "in_progress", "done", "blocked")


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def parse_date(value: str | date | None) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, date):
        return value
    return datetime.strptime(value, DATE_FORMAT).date()


def normalize_date(value: str | date | None) -> str | None:
    parsed = parse_date(value)
    return parsed.isoformat() if parsed else None


def parse_datetime(value: str | datetime | None) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(value)


def parse_tags(value: str | list[str] | tuple[str, ...] | None) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        raw_tags = value.split(",")
    else:
        raw_tags = list(value)
    return sorted({tag.strip().lower() for tag in raw_tags if tag and tag.strip()})


@dataclass
class Project:
    id: str
    name: str
    description: str = ""
    notes: str = ""
    created_at: str = field(default_factory=now_iso)
    updated_at: str = field(default_factory=now_iso)
    show_gantt: bool = True
    show_calendar: bool = True
    show_notes: bool = True

    @classmethod
    def create(cls, name: str, description: str = "") -> "Project":
        return cls(id=new_id("proj"), name=name, description=description)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Project":
        return cls(
            id=data["id"],
            name=data["name"],
            description=data.get("description", ""),
            notes=data.get("notes", ""),
            created_at=data.get("created_at") or now_iso(),
            updated_at=data.get("updated_at") or now_iso(),
            show_gantt=bool(data.get("show_gantt", True)),
            show_calendar=bool(data.get("show_calendar", True)),
            show_notes=bool(data.get("show_notes", True)),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Task:
    id: str
    project_id: str
    name: str
    description: str = ""
    priority: str = "medium"
    due_date: str | None = None
    tags: list[str] = field(default_factory=list)
    estimated_hours: float = 0.0
    allocated_hours: float = 0.0
    actual_hours: float | None = None
    status: str = "todo"
    created_at: str = field(default_factory=now_iso)
    updated_at: str = field(default_factory=now_iso)
    started_at: str | None = None
    completed_at: str | None = None
    notes: str = ""

    @classmethod
    def create(
        cls,
        project_id: str,
        name: str,
        description: str = "",
        priority: str = "medium",
        due_date: str | date | None = None,
        tags: str | list[str] | None = None,
        estimated_hours: float = 0.0,
        allocated_hours: float = 0.0,
    ) -> "Task":
        return cls(
            id=new_id("task"),
            project_id=project_id,
            name=name,
            description=description,
            priority=priority,
            due_date=normalize_date(due_date),
            tags=parse_tags(tags),
            estimated_hours=float(estimated_hours),
            allocated_hours=float(allocated_hours),
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Task":
        return cls(
            id=data["id"],
            project_id=data["project_id"],
            name=data["name"],
            description=data.get("description", ""),
            priority=data.get("priority", "medium"),
            due_date=normalize_date(data.get("due_date")),
            tags=parse_tags(data.get("tags", [])),
            estimated_hours=float(data.get("estimated_hours") or 0.0),
            allocated_hours=float(data.get("allocated_hours") or 0.0),
            actual_hours=(
                float(data["actual_hours"]) if data.get("actual_hours") is not None else None
            ),
            status=data.get("status", "todo"),
            created_at=data.get("created_at") or now_iso(),
            updated_at=data.get("updated_at") or now_iso(),
            started_at=data.get("started_at") or None,
            completed_at=data.get("completed_at") or None,
            notes=data.get("notes", ""),
        )

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["tags"] = parse_tags(self.tags)
        payload["due_date"] = normalize_date(self.due_date)
        return payload


@dataclass
class Reflection:
    id: str
    project_id: str
    date: str
    completed_task_ids: list[str] = field(default_factory=list)
    summary: str = ""
    reasons: str = ""
    blockers: str = ""
    tomorrow_plan: str = ""
    created_at: str = field(default_factory=now_iso)

    @classmethod
    def create(
        cls,
        project_id: str,
        summary: str,
        reasons: str = "",
        blockers: str = "",
        tomorrow_plan: str = "",
        completed_task_ids: list[str] | None = None,
        reflection_date: str | date | None = None,
    ) -> "Reflection":
        target_date = normalize_date(reflection_date) or date.today().isoformat()
        return cls(
            id=new_id("refl"),
            project_id=project_id,
            date=target_date,
            completed_task_ids=completed_task_ids or [],
            summary=summary,
            reasons=reasons,
            blockers=blockers,
            tomorrow_plan=tomorrow_plan,
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Reflection":
        return cls(
            id=data["id"],
            project_id=data["project_id"],
            date=normalize_date(data.get("date")) or date.today().isoformat(),
            completed_task_ids=list(data.get("completed_task_ids", [])),
            summary=data.get("summary", ""),
            reasons=data.get("reasons", ""),
            blockers=data.get("blockers", ""),
            tomorrow_plan=data.get("tomorrow_plan", ""),
            created_at=data.get("created_at") or now_iso(),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
