from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any
import json

from .models import Project, Reflection, Task


DEFAULT_STATE: dict[str, Any] = {
    "version": 1,
    "active_project_id": None,
    "projects": [],
    "tasks": [],
    "reflections": [],
    "report_history": {},
}


class TrackerStore:
    """JSON-backed store used by all services."""

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else Path("data") / "tracker_data.json"
        self.state: dict[str, Any] = deepcopy(DEFAULT_STATE)
        self.load()

    def load(self) -> dict[str, Any]:
        if not self.path.exists():
            self.state = deepcopy(DEFAULT_STATE)
            return self.state
        with self.path.open("r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        self.state = deepcopy(DEFAULT_STATE)
        self.state.update(loaded)
        self.state["projects"] = [Project.from_dict(item).to_dict() for item in self.state["projects"]]
        self.state["tasks"] = [Task.from_dict(item).to_dict() for item in self.state["tasks"]]
        self.state["reflections"] = [
            Reflection.from_dict(item).to_dict() for item in self.state["reflections"]
        ]
        return self.state

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("w", encoding="utf-8") as handle:
            json.dump(self.state, handle, ensure_ascii=False, indent=2)

    def overwrite(self, state: dict[str, Any]) -> None:
        self.state = deepcopy(DEFAULT_STATE)
        self.state.update(state)
        self.save()
        self.load()

    def projects(self) -> list[Project]:
        return [Project.from_dict(item) for item in self.state["projects"]]

    def tasks(self) -> list[Task]:
        return [Task.from_dict(item) for item in self.state["tasks"]]

    def reflections(self) -> list[Reflection]:
        return [Reflection.from_dict(item) for item in self.state["reflections"]]

    def set_projects(self, projects: list[Project]) -> None:
        self.state["projects"] = [project.to_dict() for project in projects]

    def set_tasks(self, tasks: list[Task]) -> None:
        self.state["tasks"] = [task.to_dict() for task in tasks]

    def set_reflections(self, reflections: list[Reflection]) -> None:
        self.state["reflections"] = [reflection.to_dict() for reflection in reflections]

    def active_project_id(self) -> str | None:
        return self.state.get("active_project_id")

    def set_active_project_id(self, project_id: str | None) -> None:
        self.state["active_project_id"] = project_id

    def report_history(self) -> dict[str, str]:
        return dict(self.state.get("report_history", {}))

    def set_report_history(self, history: dict[str, str]) -> None:
        self.state["report_history"] = history
