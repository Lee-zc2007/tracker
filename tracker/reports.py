from __future__ import annotations

from collections import Counter
from datetime import date, timedelta
from pathlib import Path
import re

from .models import Project, Reflection, Task, parse_date, parse_datetime
from .services import TrackerService


def week_bounds(reference_date: date | None = None) -> tuple[date, date]:
    reference = reference_date or date.today()
    start = reference - timedelta(days=reference.weekday())
    end = start + timedelta(days=6)
    return start, end


def in_week(value: str | None, start: date, end: date) -> bool:
    parsed_datetime = parse_datetime(value)
    if not parsed_datetime:
        return False
    target = parsed_datetime.date()
    return start <= target <= end


def due_in_week(task: Task, start: date, end: date) -> bool:
    due = parse_date(task.due_date)
    return bool(due and start <= due <= end)


def generate_weekly_report(
    project: Project,
    tasks: list[Task],
    reflections: list[Reflection],
    tag_stats: list[dict],
    output_dir: str | Path,
    reference_date: date | None = None,
) -> Path:
    start, end = week_bounds(reference_date)
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    report_path = output / f"{safe_filename(project.name)}_{start.isoformat()}_weekly.md"

    status_counts = Counter(task.status for task in tasks)
    created = [task for task in tasks if in_week(task.created_at, start, end)]
    completed = [task for task in tasks if in_week(task.completed_at, start, end)]
    due_this_week = [task for task in tasks if due_in_week(task, start, end)]
    today = reference_date or date.today()
    overdue = [
        task
        for task in tasks
        if task.status != "done" and task.due_date and parse_date(task.due_date) < today
    ]
    week_reflections = [
        reflection for reflection in reflections if start <= parse_date(reflection.date) <= end
    ]

    lines = [
        f"# {project.name} 周报",
        "",
        f"- 周期：{start.isoformat()} 至 {end.isoformat()}",
        f"- 总任务数：{len(tasks)}",
        f"- 已完成：{status_counts.get('done', 0)}",
        f"- 进行中：{status_counts.get('in_progress', 0)}",
        f"- 阻塞：{status_counts.get('blocked', 0)}",
        f"- 未开始：{status_counts.get('todo', 0)}",
        f"- 本周新增：{len(created)}",
        f"- 本周完成：{len(completed)}",
        f"- 本周到期：{len(due_this_week)}",
        f"- 当前逾期：{len(overdue)}",
        "",
        "## 本周完成",
    ]
    lines.extend(_task_lines(completed))
    lines.extend(["", "## 本周到期"])
    lines.extend(_task_lines(due_this_week))
    lines.extend(["", "## 当前逾期"])
    lines.extend(_task_lines(overdue))
    lines.extend(["", "## 标签统计"])
    if tag_stats:
        lines.append("| 标签 | 总数 | 完成率 | 平均完成小时 | 平均分配小时 |")
        lines.append("| --- | ---: | ---: | ---: | ---: |")
        for row in tag_stats:
            lines.append(
                "| {tag} | {total_tasks} | {rate:.1%} | {avg_done:.2f} | {avg_alloc:.2f} |".format(
                    tag=row["tag"],
                    total_tasks=int(row["total_tasks"]),
                    rate=float(row["completion_rate"]),
                    avg_done=float(row["average_completion_hours"]),
                    avg_alloc=float(row["average_allocated_hours"]),
                )
            )
    else:
        lines.append("- 暂无标签数据。")

    lines.extend(["", "## 每日反思"])
    if week_reflections:
        for reflection in week_reflections:
            lines.append(f"### {reflection.date}")
            lines.append(f"- 完成情况：{reflection.summary or '未填写'}")
            lines.append(f"- 原因：{reflection.reasons or '未填写'}")
            lines.append(f"- 阻碍：{reflection.blockers or '无'}")
            if reflection.tomorrow_plan:
                lines.append(f"- 明日计划：{reflection.tomorrow_plan}")
    else:
        lines.append("- 本周还没有反思记录。")

    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report_path


def auto_generate_weekly_reports(
    service: TrackerService,
    output_dir: str | Path,
    reference_date: date | None = None,
) -> list[Path]:
    start, _ = week_bounds(reference_date)
    week_key = start.isoformat()
    history = service.store.report_history()
    generated: list[Path] = []

    for project in service.list_projects():
        history_key = f"{project.id}:{week_key}"
        if history.get(history_key) == "generated":
            continue
        tasks = service.tasks_for_project(project.id)
        reflections = [
            reflection for reflection in service.store.reflections() if reflection.project_id == project.id
        ]
        path = generate_weekly_report(
            project=project,
            tasks=tasks,
            reflections=reflections,
            tag_stats=service.tag_statistics(project.id),
            output_dir=output_dir,
            reference_date=reference_date,
        )
        history[history_key] = "generated"
        generated.append(path)

    service.store.set_report_history(history)
    service.store.save()
    return generated


def _task_lines(tasks: list[Task]) -> list[str]:
    if not tasks:
        return ["- 无"]
    lines = []
    for task in tasks:
        due = f"，截止 {task.due_date}" if task.due_date else ""
        lines.append(
            f"- {task.name}：{task.status}，优先级 {task.priority}，分配 {task.allocated_hours:g}h{due}"
        )
    return lines


def safe_filename(value: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|]+', "_", value).strip()
    return cleaned or "project"
