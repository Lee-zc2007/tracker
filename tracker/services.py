from __future__ import annotations

from collections import Counter
from datetime import date, datetime
from pathlib import Path
from typing import Any
import json

from .models import (
    PRIORITIES,
    STATUSES,
    Project,
    Reflection,
    Task,
    new_id,
    normalize_date,
    now_iso,
    parse_date,
    parse_tags,
)
from .storage import TrackerStore


def estimate_task_hours(
    priority: str = "medium",
    due_date: str | date | None = None,
    description: str = "",
    tags: list[str] | str | None = None,
    today: date | None = None,
) -> float:
    """Estimate task effort with a transparent, replaceable heuristic."""

    normalized_priority = priority.lower()
    base_hours = {"low": 1.5, "medium": 3.0, "high": 5.0, "urgent": 7.0}
    if normalized_priority not in base_hours:
        normalized_priority = "medium"

    description_words = len(description.split())
    complexity_bonus = min(description_words / 80.0, 3.0)
    tag_bonus = min(len(parse_tags(tags)) * 0.25, 1.5)

    target_date = parse_date(due_date)
    current_date = today or date.today()
    urgency_bonus = 0.0
    if target_date:
        days_left = (target_date - current_date).days
        if days_left < 0:
            urgency_bonus = 1.5
        elif days_left <= 2:
            urgency_bonus = 1.0
        elif days_left <= 7:
            urgency_bonus = 0.5

    estimate = base_hours[normalized_priority] + complexity_bonus + tag_bonus + urgency_bonus
    return round(max(0.5, estimate), 1)


def validate_priority(priority: str) -> str:
    normalized = priority.lower().strip()
    if normalized not in PRIORITIES:
        raise ValueError(f"Unsupported priority: {priority}. Use one of {', '.join(PRIORITIES)}.")
    return normalized


def validate_status(status: str) -> str:
    normalized = status.lower().strip()
    if normalized not in STATUSES:
        raise ValueError(f"Unsupported status: {status}. Use one of {', '.join(STATUSES)}.")
    return normalized


def load_sample_state() -> dict[str, Any]:
    sample_path = Path(__file__).resolve().parents[1] / "data" / "sample_data.json"
    with sample_path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


class TrackerService:
    def __init__(self, store: TrackerStore):
        self.store = store

    def init_sample(self, force: bool = False) -> None:
        if self.store.path.exists() and not force:
            raise ValueError(f"Data file already exists: {self.store.path}")
        self.store.overwrite(load_sample_state())

    def create_project(self, name: str, description: str = "") -> Project:
        project = Project.create(name=name, description=description)
        projects = self.store.projects()
        projects.append(project)
        self.store.set_projects(projects)
        self.store.set_active_project_id(project.id)
        self.store.save()
        return project

    def list_projects(self) -> list[Project]:
        return self.store.projects()

    def resolve_project(self, selector: str | None = None) -> Project:
        projects = self.store.projects()
        if not projects:
            raise ValueError("No projects exist. Run `python -m tracker init` or create a project first.")

        target = selector or self.store.active_project_id()
        if target is None:
            return projects[0]

        lowered = target.lower()
        for project in projects:
            if project.id == target or project.name.lower() == lowered:
                return project
        raise ValueError(f"Project not found: {target}")

    def switch_project(self, selector: str) -> Project:
        project = self.resolve_project(selector)
        self.store.set_active_project_id(project.id)
        self.store.save()
        return project

    def update_project(
        self,
        selector: str | None = None,
        name: str | None = None,
        description: str | None = None,
        notes: str | None = None,
        show_gantt: bool | None = None,
        show_calendar: bool | None = None,
        show_notes: bool | None = None,
    ) -> Project:
        project = self.resolve_project(selector)
        projects = self.store.projects()
        for item in projects:
            if item.id == project.id:
                if name is not None:
                    item.name = name
                if description is not None:
                    item.description = description
                if notes is not None:
                    item.notes = notes
                if show_gantt is not None:
                    item.show_gantt = show_gantt
                if show_calendar is not None:
                    item.show_calendar = show_calendar
                if show_notes is not None:
                    item.show_notes = show_notes
                item.updated_at = now_iso()
                project = item
                break
        self.store.set_projects(projects)
        self.store.save()
        return project

    def tasks_for_project(self, selector: str | None = None) -> list[Task]:
        project = self.resolve_project(selector)
        return [task for task in self.store.tasks() if task.project_id == project.id]

    def create_task(
        self,
        name: str,
        project_selector: str | None = None,
        description: str = "",
        priority: str = "medium",
        due_date: str | date | None = None,
        tags: str | list[str] | None = None,
        estimated_hours: float | None = None,
        allocated_hours: float | None = None,
    ) -> Task:
        project = self.resolve_project(project_selector)
        normalized_priority = validate_priority(priority)
        normalized_due_date = normalize_date(due_date)
        normalized_tags = parse_tags(tags)
        estimate = (
            float(estimated_hours)
            if estimated_hours is not None
            else estimate_task_hours(normalized_priority, normalized_due_date, description, normalized_tags)
        )
        allocation = float(allocated_hours) if allocated_hours is not None else estimate
        task = Task.create(
            project_id=project.id,
            name=name,
            description=description,
            priority=normalized_priority,
            due_date=normalized_due_date,
            tags=normalized_tags,
            estimated_hours=estimate,
            allocated_hours=allocation,
        )
        tasks = self.store.tasks()
        tasks.append(task)
        self.store.set_tasks(tasks)
        self.store.save()
        return task

    def resolve_task(self, task_selector: str, project_selector: str | None = None) -> Task:
        project = self.resolve_project(project_selector)
        matches = [
            task
            for task in self.store.tasks()
            if task.project_id == project.id
            and (task.id == task_selector or task.name.lower() == task_selector.lower())
        ]
        if not matches:
            raise ValueError(f"Task not found in project {project.name}: {task_selector}")
        if len(matches) > 1:
            raise ValueError(f"Task selector is ambiguous in project {project.name}: {task_selector}")
        return matches[0]

    def edit_task(
        self,
        task_selector: str,
        project_selector: str | None = None,
        name: str | None = None,
        description: str | None = None,
        priority: str | None = None,
        due_date: str | date | None = None,
        clear_due_date: bool = False,
        tags: str | list[str] | None = None,
        status: str | None = None,
        estimated_hours: float | None = None,
        allocated_hours: float | None = None,
        actual_hours: float | None = None,
        clear_actual_hours: bool = False,
        notes: str | None = None,
        reestimate: bool = False,
    ) -> Task:
        target = self.resolve_task(task_selector, project_selector)
        tasks = self.store.tasks()
        for task in tasks:
            if task.id == target.id:
                if name is not None:
                    task.name = name
                if description is not None:
                    task.description = description
                if priority is not None:
                    task.priority = validate_priority(priority)
                if clear_due_date:
                    task.due_date = None
                if due_date is not None:
                    task.due_date = normalize_date(due_date)
                if tags is not None:
                    task.tags = parse_tags(tags)
                if estimated_hours is not None:
                    task.estimated_hours = float(estimated_hours)
                if allocated_hours is not None:
                    task.allocated_hours = float(allocated_hours)
                if clear_actual_hours:
                    task.actual_hours = None
                if actual_hours is not None:
                    task.actual_hours = float(actual_hours)
                if status is not None:
                    task.status = validate_status(status)
                    if task.status == "in_progress" and not task.started_at:
                        task.started_at = now_iso()
                    if task.status == "done" and not task.completed_at:
                        task.completed_at = now_iso()
                if notes is not None:
                    task.notes = notes
                if reestimate:
                    task.estimated_hours = estimate_task_hours(
                        task.priority, task.due_date, task.description, task.tags
                    )
                    if task.allocated_hours <= 0:
                        task.allocated_hours = task.estimated_hours
                task.updated_at = now_iso()
                target = task
                break
        self.store.set_tasks(tasks)
        self.store.save()
        return target

    def adjust_allocation(
        self, task_selector: str, hours: float, project_selector: str | None = None
    ) -> Task:
        if hours < 0:
            raise ValueError("Allocated hours cannot be negative.")
        return self._set_task_field(task_selector, project_selector, "allocated_hours", float(hours))

    def _set_task_field(
        self, task_selector: str, project_selector: str | None, field_name: str, value: Any
    ) -> Task:
        target = self.resolve_task(task_selector, project_selector)
        tasks = self.store.tasks()
        for task in tasks:
            if task.id == target.id:
                setattr(task, field_name, value)
                task.updated_at = now_iso()
                target = task
                break
        self.store.set_tasks(tasks)
        self.store.save()
        return target

    def complete_task(
        self,
        task_selector: str,
        project_selector: str | None = None,
        actual_hours: float | None = None,
        note: str | None = None,
    ) -> Task:
        target = self.resolve_task(task_selector, project_selector)
        tasks = self.store.tasks()
        for task in tasks:
            if task.id == target.id:
                task.status = "done"
                task.completed_at = now_iso()
                if not task.started_at:
                    task.started_at = task.created_at
                if actual_hours is not None:
                    task.actual_hours = float(actual_hours)
                if note:
                    task.notes = note if not task.notes else f"{task.notes}\n{note}"
                task.updated_at = now_iso()
                target = task
                break
        self.store.set_tasks(tasks)
        self.store.save()
        return target

    def delete_task(self, task_selector: str, project_selector: str | None = None) -> Task:
        target = self.resolve_task(task_selector, project_selector)
        tasks = [task for task in self.store.tasks() if task.id != target.id]
        reflections = self.store.reflections()
        for reflection in reflections:
            if target.id in reflection.completed_task_ids:
                reflection.completed_task_ids = [
                    task_id for task_id in reflection.completed_task_ids if task_id != target.id
                ]
        self.store.set_tasks(tasks)
        self.store.set_reflections(reflections)
        self.store.save()
        return target

    def record_reflection(
        self,
        summary: str,
        reasons: str = "",
        blockers: str = "",
        tomorrow_plan: str = "",
        completed_tasks: str | list[str] | None = None,
        reflection_date: str | date | None = None,
        project_selector: str | None = None,
    ) -> Reflection:
        project = self.resolve_project(project_selector)
        task_ids = self._resolve_task_list(completed_tasks, project.id)
        reflection = Reflection.create(
            project_id=project.id,
            summary=summary,
            reasons=reasons,
            blockers=blockers,
            tomorrow_plan=tomorrow_plan,
            completed_task_ids=task_ids,
            reflection_date=reflection_date,
        )
        reflections = self.store.reflections()
        reflections.append(reflection)
        self.store.set_reflections(reflections)
        self.store.save()
        return reflection

    def reflections_for_project(self, selector: str | None = None) -> list[Reflection]:
        project = self.resolve_project(selector)
        return [
            reflection
            for reflection in self.store.reflections()
            if reflection.project_id == project.id
        ]

    def _resolve_task_list(self, completed_tasks: str | list[str] | None, project_id: str) -> list[str]:
        if completed_tasks is None:
            return []
        if isinstance(completed_tasks, str):
            selectors = [item.strip() for item in completed_tasks.split(",") if item.strip()]
        else:
            selectors = completed_tasks
        project = next(project for project in self.store.projects() if project.id == project_id)
        resolved_ids: list[str] = []
        for selector in selectors:
            resolved_ids.append(self.resolve_task(selector, project.name).id)
        return resolved_ids

    def tag_statistics(self, project_selector: str | None = None) -> list[dict[str, Any]]:
        tasks = self.tasks_for_project(project_selector)
        rows: list[dict[str, Any]] = []
        for task in tasks:
            tags = task.tags or ["untagged"]
            for tag in tags:
                rows.append(
                    {
                        "tag": tag,
                        "status": task.status,
                        "estimated_hours": task.estimated_hours,
                        "allocated_hours": task.allocated_hours,
                        "actual_hours": task.actual_hours,
                    }
                )
        if not rows:
            return []

        try:
            import pandas as pd

            frame = pd.DataFrame(rows)
            frame["is_done"] = frame["status"].eq("done")
            frame["completion_hours"] = frame["actual_hours"].fillna(frame["allocated_hours"])
            grouped = (
                frame.groupby("tag")
                .agg(
                    total_tasks=("tag", "size"),
                    completed_tasks=("is_done", "sum"),
                    average_completion_hours=("completion_hours", "mean"),
                    average_allocated_hours=("allocated_hours", "mean"),
                    average_estimated_hours=("estimated_hours", "mean"),
                )
                .reset_index()
            )
            grouped["completion_rate"] = grouped["completed_tasks"] / grouped["total_tasks"]
            return grouped.round(3).to_dict(orient="records")
        except ImportError:
            return self._tag_statistics_without_pandas(rows)

    def _tag_statistics_without_pandas(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        by_tag: dict[str, list[dict[str, Any]]] = {}
        for row in rows:
            by_tag.setdefault(row["tag"], []).append(row)
        stats = []
        for tag, items in sorted(by_tag.items()):
            total = len(items)
            completed = sum(1 for item in items if item["status"] == "done")
            completion_hours = [
                item["actual_hours"] if item["actual_hours"] is not None else item["allocated_hours"]
                for item in items
            ]
            stats.append(
                {
                    "tag": tag,
                    "total_tasks": total,
                    "completed_tasks": completed,
                    "average_completion_hours": round(sum(completion_hours) / total, 3),
                    "average_allocated_hours": round(
                        sum(item["allocated_hours"] for item in items) / total, 3
                    ),
                    "average_estimated_hours": round(
                        sum(item["estimated_hours"] for item in items) / total, 3
                    ),
                    "completion_rate": round(completed / total, 3),
                }
            )
        return stats

    def project_summary(self, project_selector: str | None = None) -> dict[str, Any]:
        project = self.resolve_project(project_selector)
        tasks = self.tasks_for_project(project.id)
        counts = Counter(task.status for task in tasks)
        return {
            "project": project,
            "total_tasks": len(tasks),
            "status_counts": dict(counts),
            "allocated_hours": round(sum(task.allocated_hours for task in tasks), 2),
            "actual_hours": round(sum(task.actual_hours or 0 for task in tasks), 2),
        }
