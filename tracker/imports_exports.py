from __future__ import annotations

from pathlib import Path
from typing import Any
import csv
import json

from .models import Task, new_id, parse_tags
from .services import TrackerService, validate_priority, validate_status


CSV_FIELDS = [
    "id",
    "project_id",
    "name",
    "description",
    "priority",
    "due_date",
    "tags",
    "estimated_hours",
    "allocated_hours",
    "actual_hours",
    "status",
    "created_at",
    "updated_at",
    "started_at",
    "completed_at",
    "notes",
]


def export_json(service: TrackerService, output_path: str | Path) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(service.store.state, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return output


def import_json(service: TrackerService, input_path: str | Path) -> None:
    path = Path(input_path)
    state = json.loads(path.read_text(encoding="utf-8"))
    service.store.overwrite(state)


def export_tasks_csv(
    service: TrackerService,
    output_path: str | Path,
    project_selector: str | None = None,
) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    tasks = service.tasks_for_project(project_selector)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for task in tasks:
            row = task.to_dict()
            row["tags"] = ",".join(row["tags"])
            writer.writerow(row)
    return output


def import_tasks_csv(
    service: TrackerService,
    input_path: str | Path,
    project_selector: str | None = None,
) -> list[Task]:
    project = service.resolve_project(project_selector)
    imported: list[Task] = []
    existing_ids = {task.id for task in service.store.tasks()}
    with Path(input_path).open("r", newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            priority = validate_priority(row.get("priority") or "medium")
            status = validate_status(row.get("status") or "todo")
            task = Task.from_dict(
                {
                    **row,
                    "id": row.get("id") or "",
                    "project_id": project.id,
                    "priority": priority,
                    "status": status,
                    "tags": parse_tags(row.get("tags")),
                    "estimated_hours": _float_or_zero(row.get("estimated_hours")),
                    "allocated_hours": _float_or_zero(row.get("allocated_hours")),
                    "actual_hours": _float_or_none(row.get("actual_hours")),
                }
            )
            if not task.id or task.id in existing_ids:
                task.id = new_id("task")
            existing_ids.add(task.id)
            imported.append(task)

    tasks = service.store.tasks()
    tasks.extend(imported)
    service.store.set_tasks(tasks)
    service.store.save()
    return imported


def _float_or_zero(value: Any) -> float:
    if value in (None, ""):
        return 0.0
    return float(value)


def _float_or_none(value: Any) -> float | None:
    if value in (None, ""):
        return None
    return float(value)
