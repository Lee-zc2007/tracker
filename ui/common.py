from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterable

import pandas as pd
import streamlit as st

from tracker.models import PRIORITIES, STATUSES, Project, Task, parse_date
from tracker.services import TrackerService
from tracker.storage import TrackerStore


ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DATA_PATH = ROOT_DIR / "data" / "tracker_data.json"


def get_service() -> TrackerService:
    data_path = Path(st.session_state.get("data_path", DEFAULT_DATA_PATH))
    return TrackerService(TrackerStore(data_path))


def render_sidebar(service: TrackerService) -> Project | None:
    st.sidebar.header("项目")
    st.sidebar.caption(f"数据文件：`{service.store.path}`")

    projects = service.list_projects()
    if not projects:
        if service.store.path.exists():
            st.sidebar.warning("数据文件存在，但当前没有项目。")
        if st.sidebar.button("载入示例数据", use_container_width=True):
            service.init_sample(force=True)
            set_flash("已载入示例数据。")
            st.rerun()
        _create_project_form(service, expanded=True)
        return None

    active_id = service.store.active_project_id() or projects[0].id
    labels = [_project_label(project) for project in projects]
    id_by_label = {label: project.id for label, project in zip(labels, projects)}
    active_label = next(
        (label for label, project in zip(labels, projects) if project.id == active_id),
        labels[0],
    )
    selected_label = st.sidebar.selectbox("当前项目", labels, index=labels.index(active_label))
    selected_id = id_by_label[selected_label]
    if selected_id != active_id:
        service.switch_project(selected_id)
        st.session_state["active_project_id"] = selected_id
        st.rerun()

    project = service.resolve_project(selected_id)
    _create_project_form(service, expanded=False)
    _edit_project_form(service, project)
    return project


def _create_project_form(service: TrackerService, expanded: bool) -> None:
    with st.sidebar.expander("新建项目", expanded=expanded):
        with st.form("sidebar_create_project"):
            name = st.text_input("项目名称")
            description = st.text_area("项目描述", height=80)
            submitted = st.form_submit_button("创建项目", use_container_width=True)
            if submitted:
                if not name.strip():
                    st.error("项目名称不能为空。")
                    return
                project = service.create_project(name.strip(), description.strip())
                set_flash(f"已创建项目：{project.name}")
                st.rerun()


def _edit_project_form(service: TrackerService, project: Project) -> None:
    with st.sidebar.expander("编辑当前项目", expanded=False):
        with st.form("sidebar_edit_project"):
            name = st.text_input("项目名称", value=project.name)
            description = st.text_area("项目描述", value=project.description, height=80)
            show_gantt = st.checkbox("显示甘特图", value=project.show_gantt)
            show_calendar = st.checkbox("显示日历", value=project.show_calendar)
            show_notes = st.checkbox("显示记事区", value=project.show_notes)
            submitted = st.form_submit_button("保存项目", use_container_width=True)
            if submitted:
                if not name.strip():
                    st.error("项目名称不能为空。")
                    return
                updated = service.update_project(
                    selector=project.id,
                    name=name.strip(),
                    description=description.strip(),
                    show_gantt=show_gantt,
                    show_calendar=show_calendar,
                    show_notes=show_notes,
                )
                set_flash(f"已更新项目：{updated.name}")
                st.rerun()


def _project_label(project: Project) -> str:
    return f"{project.name} · {project.id[-6:]}"


def task_dataframe(tasks: Iterable[Task]) -> pd.DataFrame:
    rows = []
    for task in tasks:
        rows.append(
            {
                "任务": task.name,
                "状态": task.status,
                "优先级": task.priority,
                "截止日期": task.due_date or "",
                "预计耗时": task.estimated_hours,
                "分配耗时": task.allocated_hours,
                "实际耗时": task.actual_hours,
                "标签": ", ".join(task.tags),
                "ID": task.id,
            }
        )
    return pd.DataFrame(rows)


def all_tags(tasks: Iterable[Task]) -> list[str]:
    tags = sorted({tag for task in tasks for tag in task.tags})
    return tags


def date_or_none(value: str | date | None) -> date | None:
    if value in (None, ""):
        return None
    return parse_date(value)


def format_rate(value: float) -> str:
    return f"{value * 100:.1f}%"


def upcoming_tasks(tasks: Iterable[Task], days: int = 7) -> list[Task]:
    today = date.today()
    limit = today + timedelta(days=days)
    return [
        task
        for task in tasks
        if task.status != "done"
        and task.due_date
        and today <= parse_date(task.due_date) <= limit
    ]


def overdue_tasks(tasks: Iterable[Task]) -> list[Task]:
    today = date.today()
    return [
        task
        for task in tasks
        if task.status != "done" and task.due_date and parse_date(task.due_date) < today
    ]


def parse_date_input(value: str) -> date | None:
    value = value.strip()
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError("日期格式应为 YYYY-MM-DD。") from exc


def set_flash(message: str) -> None:
    st.session_state["flash"] = message


def show_flash() -> None:
    message = st.session_state.pop("flash", None)
    if message:
        st.success(message)


def priority_options() -> list[str]:
    return list(PRIORITIES)


def status_options() -> list[str]:
    return list(STATUSES)
