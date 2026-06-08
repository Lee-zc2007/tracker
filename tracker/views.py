from __future__ import annotations

from calendar import month_name, monthcalendar
from datetime import date, timedelta
from pathlib import Path
import math

from .models import Project, Task, parse_date, parse_datetime


def task_window(task: Task) -> tuple[date, date]:
    due_date = parse_date(task.due_date)
    completed = parse_datetime(task.completed_at)
    started = parse_datetime(task.started_at)
    created = parse_datetime(task.created_at)

    end_date = completed.date() if completed else due_date
    duration_days = max(1, math.ceil((task.allocated_hours or task.estimated_hours or 2.0) / 4.0))

    if started:
        start_date = started.date()
    elif end_date:
        start_date = end_date - timedelta(days=duration_days - 1)
    elif created:
        start_date = created.date()
    else:
        start_date = date.today()

    if end_date is None:
        end_date = start_date + timedelta(days=duration_days - 1)
    if end_date < start_date:
        end_date = start_date
    return start_date, end_date


def export_gantt(project: Project, tasks: list[Task], output_path: str | Path) -> Path:
    try:
        import matplotlib.dates as mdates
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise RuntimeError("matplotlib is required for Gantt chart export.") from exc

    visible_tasks = sorted(tasks, key=lambda item: task_window(item)[0])
    if not visible_tasks:
        raise ValueError(f"No tasks found for project {project.name}.")

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    fig_height = max(3.5, 0.55 * len(visible_tasks) + 1.5)
    fig, ax = plt.subplots(figsize=(11, fig_height))
    colors = {
        "todo": "#7aa2f7",
        "in_progress": "#f4a261",
        "done": "#2a9d8f",
        "blocked": "#e76f51",
    }

    for index, task in enumerate(visible_tasks):
        start, end = task_window(task)
        width = (end - start).days + 1
        ax.barh(
            index,
            width,
            left=mdates.date2num(start),
            height=0.38,
            color=colors.get(task.status, "#7aa2f7"),
        )
        label = f"{task.name} ({task.allocated_hours:g}h)"
        ax.text(mdates.date2num(end) + 0.1, index, label, va="center", fontsize=9)

    ax.set_yticks(range(len(visible_tasks)))
    ax.set_yticklabels([task.priority for task in visible_tasks])
    ax.set_xlabel("Date")
    ax.set_title(f"{project.name} - Gantt")
    ax.grid(axis="x", linestyle="--", alpha=0.35)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m-%d"))
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(output, dpi=160)
    plt.close(fig)
    return output


def render_calendar(project: Project, tasks: list[Task], year: int, month: int) -> str:
    due_tasks: dict[int, list[Task]] = {}
    for task in tasks:
        due = parse_date(task.due_date)
        if due and due.year == year and due.month == month:
            due_tasks.setdefault(due.day, []).append(task)

    lines = [f"{project.name} - {month_name[month]} {year}", "Mon Tue Wed Thu Fri Sat Sun"]
    for week in monthcalendar(year, month):
        day_cells = []
        for day in week:
            if day == 0:
                day_cells.append("   ")
                continue
            marker = "*" if day in due_tasks else " "
            day_cells.append(f"{day:02d}{marker}")
        lines.append(" ".join(day_cells))

    if due_tasks:
        lines.append("")
        lines.append("Due tasks")
        for day in sorted(due_tasks):
            for task in sorted(due_tasks[day], key=lambda item: item.priority):
                tags = f" [{', '.join(task.tags)}]" if task.tags else ""
                lines.append(f"- {year}-{month:02d}-{day:02d}: {task.name} ({task.status}, {task.priority}){tags}")
    return "\n".join(lines)
