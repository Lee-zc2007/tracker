from __future__ import annotations

from datetime import date
from pathlib import Path
import argparse
import sys

from .imports_exports import export_json, export_tasks_csv, import_json, import_tasks_csv
from .models import PRIORITIES, STATUSES, Project, Task
from .reports import auto_generate_weekly_reports, generate_weekly_report
from .services import TrackerService
from .storage import TrackerStore
from .views import export_gantt, render_calendar


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not hasattr(args, "handler"):
        parser.print_help()
        return 0

    store = TrackerStore(args.data)
    service = TrackerService(store)
    try:
        result = args.handler(args, service)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if result:
        print(result)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tracker", description="Local progress management agent")
    parser.add_argument("--data", default=None, help="Path to tracker JSON data file")
    subparsers = parser.add_subparsers(dest="command")

    init_parser = subparsers.add_parser("init", help="Initialize with sample data")
    init_parser.add_argument("--force", action="store_true", help="Overwrite existing data file")
    init_parser.set_defaults(handler=handle_init)

    project_parser = subparsers.add_parser("project", help="Manage projects")
    project_sub = project_parser.add_subparsers(dest="project_command", required=True)
    project_list = project_sub.add_parser("list", help="List projects")
    project_list.set_defaults(handler=handle_project_list)
    project_show = project_sub.add_parser("show", help="Show project dashboard and notes")
    add_project_selector(project_show)
    project_show.set_defaults(handler=handle_project_show)
    project_create = project_sub.add_parser("create", help="Create project")
    project_create.add_argument("name")
    project_create.add_argument("--description", default="")
    project_create.set_defaults(handler=handle_project_create)
    project_switch = project_sub.add_parser("switch", help="Switch active project")
    project_switch.add_argument("project")
    project_switch.set_defaults(handler=handle_project_switch)
    project_edit = project_sub.add_parser("edit", help="Edit project")
    add_project_selector(project_edit)
    project_edit.add_argument("--name")
    project_edit.add_argument("--description")
    project_edit.add_argument("--notes")
    project_edit.add_argument("--show-gantt", choices=["yes", "no"])
    project_edit.add_argument("--show-calendar", choices=["yes", "no"])
    project_edit.add_argument("--show-notes", choices=["yes", "no"])
    project_edit.set_defaults(handler=handle_project_edit)

    task_parser = subparsers.add_parser("task", help="Manage tasks")
    task_sub = task_parser.add_subparsers(dest="task_command", required=True)
    task_list = task_sub.add_parser("list", help="List tasks")
    add_project_selector(task_list)
    task_list.add_argument("--status", choices=STATUSES)
    task_list.add_argument("--tag")
    task_list.set_defaults(handler=handle_task_list)
    task_add = task_sub.add_parser("add", help="Create task")
    add_project_selector(task_add)
    task_add.add_argument("name")
    task_add.add_argument("--description", default="")
    task_add.add_argument("--priority", choices=PRIORITIES, default="medium")
    task_add.add_argument("--due")
    task_add.add_argument("--tags", default="")
    task_add.add_argument("--estimate-hours", type=float)
    task_add.add_argument("--allocated-hours", type=float)
    task_add.set_defaults(handler=handle_task_add)
    task_edit = task_sub.add_parser("edit", help="Edit task")
    add_project_selector(task_edit)
    task_edit.add_argument("task")
    task_edit.add_argument("--name")
    task_edit.add_argument("--description")
    task_edit.add_argument("--priority", choices=PRIORITIES)
    task_edit.add_argument("--due")
    task_edit.add_argument("--tags")
    task_edit.add_argument("--status", choices=STATUSES)
    task_edit.add_argument("--notes")
    task_edit.add_argument("--reestimate", action="store_true")
    task_edit.set_defaults(handler=handle_task_edit)
    task_allocate = task_sub.add_parser("allocate", help="Adjust allocated hours")
    add_project_selector(task_allocate)
    task_allocate.add_argument("task")
    task_allocate.add_argument("--hours", type=float, required=True)
    task_allocate.set_defaults(handler=handle_task_allocate)
    task_complete = task_sub.add_parser("complete", help="Mark task as done")
    add_project_selector(task_complete)
    task_complete.add_argument("task")
    task_complete.add_argument("--actual-hours", type=float)
    task_complete.add_argument("--note")
    task_complete.set_defaults(handler=handle_task_complete)

    reflect_parser = subparsers.add_parser("reflect", help="Daily reflection")
    reflect_sub = reflect_parser.add_subparsers(dest="reflect_command", required=True)
    reflect_add = reflect_sub.add_parser("add", help="Add daily reflection")
    add_project_selector(reflect_add)
    reflect_add.add_argument("--date")
    reflect_add.add_argument("--summary", required=True)
    reflect_add.add_argument("--reasons", default="")
    reflect_add.add_argument("--blockers", default="")
    reflect_add.add_argument("--tomorrow-plan", default="")
    reflect_add.add_argument("--tasks", default="")
    reflect_add.set_defaults(handler=handle_reflect_add)

    stats_parser = subparsers.add_parser("stats", help="Statistics")
    stats_sub = stats_parser.add_subparsers(dest="stats_command", required=True)
    stats_tags = stats_sub.add_parser("tags", help="Tag statistics")
    add_project_selector(stats_tags)
    stats_tags.set_defaults(handler=handle_stats_tags)

    view_parser = subparsers.add_parser("view", help="Views")
    view_sub = view_parser.add_subparsers(dest="view_command", required=True)
    view_gantt = view_sub.add_parser("gantt", help="Export Gantt chart")
    add_project_selector(view_gantt)
    view_gantt.add_argument("--output", default="exports/gantt.png")
    view_gantt.set_defaults(handler=handle_view_gantt)
    view_calendar = view_sub.add_parser("calendar", help="Render calendar view")
    add_project_selector(view_calendar)
    view_calendar.add_argument("--year", type=int, default=date.today().year)
    view_calendar.add_argument("--month", type=int, default=date.today().month)
    view_calendar.set_defaults(handler=handle_view_calendar)

    report_parser = subparsers.add_parser("report", help="Reports")
    report_sub = report_parser.add_subparsers(dest="report_command", required=True)
    report_weekly = report_sub.add_parser("weekly", help="Generate weekly report")
    add_project_selector(report_weekly)
    report_weekly.add_argument("--output-dir", default="reports")
    report_weekly.add_argument("--date", help="Reference date in YYYY-MM-DD")
    report_weekly.set_defaults(handler=handle_report_weekly)
    report_auto = report_sub.add_parser("auto-weekly", help="Generate each project report once per week")
    report_auto.add_argument("--output-dir", default="reports")
    report_auto.add_argument("--date", help="Reference date in YYYY-MM-DD")
    report_auto.set_defaults(handler=handle_report_auto)

    export_parser = subparsers.add_parser("export", help="Export data")
    add_project_selector(export_parser)
    export_parser.add_argument("--format", choices=["json", "csv"], required=True)
    export_parser.add_argument("--output", required=True)
    export_parser.set_defaults(handler=handle_export)

    import_parser = subparsers.add_parser("import", help="Import data")
    add_project_selector(import_parser)
    import_parser.add_argument("--format", choices=["json", "csv"], required=True)
    import_parser.add_argument("--input", required=True)
    import_parser.set_defaults(handler=handle_import)

    return parser


def add_project_selector(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--project", help="Project id or exact project name")


def handle_init(args: argparse.Namespace, service: TrackerService) -> str:
    service.init_sample(force=args.force)
    return f"Initialized sample data at {service.store.path}"


def handle_project_list(args: argparse.Namespace, service: TrackerService) -> str:
    active_id = service.store.active_project_id()
    rows = []
    for project in service.list_projects():
        rows.append(
            [
                "*" if project.id == active_id else "",
                project.name,
                project.id,
                project.description,
                _visibility(project),
            ]
        )
    return format_table(["Active", "Name", "ID", "Description", "Visible"], rows)


def handle_project_show(args: argparse.Namespace, service: TrackerService) -> str:
    summary = service.project_summary(args.project)
    project = summary["project"]
    lines = [
        f"Project: {project.name}",
        f"ID: {project.id}",
        f"Description: {project.description or '-'}",
        f"Visible areas: {_visibility(project)}",
        f"Tasks: {summary['total_tasks']}",
        f"Allocated hours: {summary['allocated_hours']:g}",
        f"Actual hours: {summary['actual_hours']:g}",
        "",
        "Status",
    ]
    status_rows = [[status, count] for status, count in sorted(summary["status_counts"].items())]
    lines.append(format_table(["Status", "Count"], status_rows))
    lines.append("")
    lines.append("Notes")
    lines.append(project.notes if project.show_notes and project.notes else ("(hidden)" if not project.show_notes else "(empty)"))
    return "\n".join(lines)


def handle_project_create(args: argparse.Namespace, service: TrackerService) -> str:
    project = service.create_project(args.name, args.description)
    return f"Created and switched to project: {project.name} ({project.id})"


def handle_project_switch(args: argparse.Namespace, service: TrackerService) -> str:
    project = service.switch_project(args.project)
    return f"Active project: {project.name} ({project.id})"


def handle_project_edit(args: argparse.Namespace, service: TrackerService) -> str:
    project = service.update_project(
        selector=args.project,
        name=args.name,
        description=args.description,
        notes=args.notes,
        show_gantt=_yes_no(args.show_gantt),
        show_calendar=_yes_no(args.show_calendar),
        show_notes=_yes_no(args.show_notes),
    )
    return f"Updated project: {project.name}"


def handle_task_list(args: argparse.Namespace, service: TrackerService) -> str:
    tasks = service.tasks_for_project(args.project)
    if args.status:
        tasks = [task for task in tasks if task.status == args.status]
    if args.tag:
        wanted = args.tag.lower()
        tasks = [task for task in tasks if wanted in task.tags]
    rows = [
        [
            task.name,
            task.status,
            task.priority,
            task.due_date or "",
            f"{task.estimated_hours:g}",
            f"{task.allocated_hours:g}",
            "" if task.actual_hours is None else f"{task.actual_hours:g}",
            ",".join(task.tags),
        ]
        for task in sorted(tasks, key=lambda item: (item.due_date or "9999-12-31", item.priority, item.name))
    ]
    return format_table(
        ["Name", "Status", "Priority", "Due", "Est", "Alloc", "Actual", "Tags"],
        rows,
    )


def handle_task_add(args: argparse.Namespace, service: TrackerService) -> str:
    task = service.create_task(
        name=args.name,
        project_selector=args.project,
        description=args.description,
        priority=args.priority,
        due_date=args.due,
        tags=args.tags,
        estimated_hours=args.estimate_hours,
        allocated_hours=args.allocated_hours,
    )
    return (
        f"Created task: {task.name} ({task.id}) "
        f"estimated={task.estimated_hours:g}h allocated={task.allocated_hours:g}h"
    )


def handle_task_edit(args: argparse.Namespace, service: TrackerService) -> str:
    task = service.edit_task(
        task_selector=args.task,
        project_selector=args.project,
        name=args.name,
        description=args.description,
        priority=args.priority,
        due_date=args.due,
        tags=args.tags,
        status=args.status,
        notes=args.notes,
        reestimate=args.reestimate,
    )
    return f"Updated task: {task.name}"


def handle_task_allocate(args: argparse.Namespace, service: TrackerService) -> str:
    task = service.adjust_allocation(args.task, args.hours, args.project)
    return f"Allocated {task.allocated_hours:g}h to task: {task.name}"


def handle_task_complete(args: argparse.Namespace, service: TrackerService) -> str:
    task = service.complete_task(args.task, args.project, args.actual_hours, args.note)
    return f"Completed task: {task.name}"


def handle_reflect_add(args: argparse.Namespace, service: TrackerService) -> str:
    reflection = service.record_reflection(
        summary=args.summary,
        reasons=args.reasons,
        blockers=args.blockers,
        tomorrow_plan=args.tomorrow_plan,
        completed_tasks=args.tasks,
        reflection_date=args.date,
        project_selector=args.project,
    )
    return f"Recorded reflection for {reflection.date}"


def handle_stats_tags(args: argparse.Namespace, service: TrackerService) -> str:
    stats = service.tag_statistics(args.project)
    rows = [
        [
            row["tag"],
            int(row["total_tasks"]),
            int(row["completed_tasks"]),
            f"{float(row['completion_rate']) * 100:.1f}%",
            f"{float(row['average_completion_hours']):.2f}",
            f"{float(row['average_allocated_hours']):.2f}",
        ]
        for row in stats
    ]
    return format_table(
        ["Tag", "Total", "Done", "Rate", "Avg Done h", "Avg Alloc h"],
        rows,
    )


def handle_view_gantt(args: argparse.Namespace, service: TrackerService) -> str:
    project = service.resolve_project(args.project)
    if not project.show_gantt:
        return f"Gantt view is hidden for project: {project.name}"
    output = export_gantt(project, service.tasks_for_project(project.id), args.output)
    return f"Gantt chart exported: {output}"


def handle_view_calendar(args: argparse.Namespace, service: TrackerService) -> str:
    project = service.resolve_project(args.project)
    if not project.show_calendar:
        return f"Calendar view is hidden for project: {project.name}"
    return render_calendar(project, service.tasks_for_project(project.id), args.year, args.month)


def handle_report_weekly(args: argparse.Namespace, service: TrackerService) -> str:
    project = service.resolve_project(args.project)
    reference = date.fromisoformat(args.date) if args.date else None
    reflections = [
        reflection for reflection in service.store.reflections() if reflection.project_id == project.id
    ]
    path = generate_weekly_report(
        project=project,
        tasks=service.tasks_for_project(project.id),
        reflections=reflections,
        tag_stats=service.tag_statistics(project.id),
        output_dir=args.output_dir,
        reference_date=reference,
    )
    return f"Weekly report generated: {path}"


def handle_report_auto(args: argparse.Namespace, service: TrackerService) -> str:
    reference = date.fromisoformat(args.date) if args.date else None
    paths = auto_generate_weekly_reports(service, args.output_dir, reference)
    if not paths:
        return "No weekly reports generated; this week is already up to date."
    return "Generated reports:\n" + "\n".join(f"- {path}" for path in paths)


def handle_export(args: argparse.Namespace, service: TrackerService) -> str:
    if args.format == "json":
        path = export_json(service, args.output)
    else:
        path = export_tasks_csv(service, args.output, args.project)
    return f"Exported {args.format}: {path}"


def handle_import(args: argparse.Namespace, service: TrackerService) -> str:
    if args.format == "json":
        import_json(service, args.input)
        return f"Imported JSON snapshot: {args.input}"
    tasks = import_tasks_csv(service, args.input, args.project)
    return f"Imported {len(tasks)} tasks from CSV: {args.input}"


def format_table(headers: list[str], rows: list[list[object]]) -> str:
    if not rows:
        return "(no rows)"
    string_rows = [[str(cell) for cell in row] for row in rows]
    widths = [
        max(len(header), *(len(row[index]) for row in string_rows))
        for index, header in enumerate(headers)
    ]
    header_line = "  ".join(header.ljust(widths[index]) for index, header in enumerate(headers))
    separator = "  ".join("-" * width for width in widths)
    body = [
        "  ".join(row[index].ljust(widths[index]) for index in range(len(headers)))
        for row in string_rows
    ]
    return "\n".join([header_line, separator, *body])


def _yes_no(value: str | None) -> bool | None:
    if value is None:
        return None
    return value == "yes"


def _visibility(project: Project) -> str:
    enabled = []
    if project.show_gantt:
        enabled.append("gantt")
    if project.show_calendar:
        enabled.append("calendar")
    if project.show_notes:
        enabled.append("notes")
    return ",".join(enabled) or "none"


if __name__ == "__main__":
    raise SystemExit(main())
