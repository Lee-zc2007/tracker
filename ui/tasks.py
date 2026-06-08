from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import streamlit as st

from tracker.imports_exports import export_json, export_tasks_csv, import_tasks_csv
from tracker.models import Project, Task, parse_tags
from tracker.services import TrackerService
from ui.common import (
    ROOT_DIR,
    all_tags,
    date_or_none,
    parse_date_input,
    priority_options,
    set_flash,
    status_options,
    task_dataframe,
)


SORT_FIELDS = {
    "截止日期": "due_date",
    "优先级": "priority",
    "状态": "status",
    "预计耗时": "estimated_hours",
    "分配耗时": "allocated_hours",
    "实际耗时": "actual_hours",
    "任务名称": "name",
}


def render(service: TrackerService, project: Project) -> None:
    st.subheader("任务管理")
    tasks = service.tasks_for_project(project.id)

    with st.expander("新增任务", expanded=False):
        _create_task_form(service, project)

    with st.expander("数据导入/导出", expanded=False):
        _import_export_tools(service, project)

    filtered = _filters(tasks)
    filtered = _sort_tasks(filtered)
    st.dataframe(task_dataframe(filtered), use_container_width=True, hide_index=True)

    st.markdown("#### 编辑或删除任务")
    if not tasks:
        st.info("当前项目还没有任务。")
        return
    selected = st.selectbox(
        "选择任务",
        tasks,
        format_func=lambda task: f"{task.name} · {task.status} · {task.id[-6:]}",
    )
    _edit_task_form(service, project, selected)
    _delete_task_form(service, project, selected)


def _create_task_form(service: TrackerService, project: Project) -> None:
    with st.form("create_task_form"):
        name = st.text_input("任务名称")
        description = st.text_area("描述", height=100)
        col1, col2, col3 = st.columns(3)
        priority = col1.selectbox("优先级", priority_options(), index=1)
        status = col2.selectbox("状态", status_options(), index=0)
        due_enabled = col3.checkbox("设置截止日期", value=True)
        due_date = st.date_input("截止日期", value=date.today()) if due_enabled else None
        tag_text = st.text_input("标签", placeholder="例如：work,release,docs")
        col4, col5, col6 = st.columns(3)
        estimated_hours = col4.number_input("预计耗时", min_value=0.0, step=0.5, value=0.0)
        allocated_hours = col5.number_input("分配耗时", min_value=0.0, step=0.5, value=0.0)
        actual_enabled = col6.checkbox("记录实际耗时", value=False)
        actual_hours = st.number_input("实际耗时", min_value=0.0, step=0.5, value=0.0) if actual_enabled else None

        submitted = st.form_submit_button("新增任务", use_container_width=True)
        if submitted:
            if not name.strip():
                st.error("任务名称不能为空。")
                return
            estimate = estimated_hours if estimated_hours > 0 else None
            allocation = allocated_hours if allocated_hours > 0 else None
            task = service.create_task(
                name=name.strip(),
                project_selector=project.id,
                description=description.strip(),
                priority=priority,
                due_date=due_date,
                tags=tag_text,
                estimated_hours=estimate,
                allocated_hours=allocation,
            )
            service.edit_task(
                task.id,
                project_selector=project.id,
                status=status,
                actual_hours=actual_hours,
            )
            set_flash(f"已新增任务：{task.name}")
            st.rerun()


def _filters(tasks: list[Task]) -> list[Task]:
    st.markdown("#### 筛选")
    col1, col2, col3, col4 = st.columns(4)
    status = col1.selectbox("状态", ["全部", *status_options()])
    priority = col2.selectbox("优先级", ["全部", *priority_options()])
    tags = all_tags(tasks)
    tag = col3.selectbox("标签", ["全部", *tags])
    due_filter = col4.selectbox("截止日期", ["全部", "逾期", "7 天内", "无截止日期"])

    today = date.today()
    result = tasks
    if status != "全部":
        result = [task for task in result if task.status == status]
    if priority != "全部":
        result = [task for task in result if task.priority == priority]
    if tag != "全部":
        result = [task for task in result if tag in task.tags]
    if due_filter == "逾期":
        result = [
            task
            for task in result
            if task.status != "done" and task.due_date and date_or_none(task.due_date) < today
        ]
    elif due_filter == "7 天内":
        result = [
            task
            for task in result
            if task.due_date
            and today <= date_or_none(task.due_date) <= today + timedelta(days=7)
        ]
    elif due_filter == "无截止日期":
        result = [task for task in result if not task.due_date]
    return result


def _sort_tasks(tasks: list[Task]) -> list[Task]:
    col1, col2 = st.columns([2, 1])
    sort_label = col1.selectbox("排序", list(SORT_FIELDS.keys()))
    descending = col2.checkbox("降序", value=False)
    field_name = SORT_FIELDS[sort_label]
    priority_rank = {"urgent": 0, "high": 1, "medium": 2, "low": 3}

    def key(task: Task):
        value = getattr(task, field_name)
        if field_name == "priority":
            return priority_rank.get(task.priority, 99)
        if field_name == "due_date":
            return value or "9999-12-31"
        if value is None:
            return -1 if descending else 10**9
        return value

    return sorted(tasks, key=key, reverse=descending)


def _edit_task_form(service: TrackerService, project: Project, task: Task) -> None:
    with st.form("edit_task_form"):
        name = st.text_input("任务名称", value=task.name)
        description = st.text_area("描述", value=task.description, height=100)
        col1, col2, col3 = st.columns(3)
        priority = col1.selectbox("优先级", priority_options(), index=priority_options().index(task.priority))
        status = col2.selectbox("状态", status_options(), index=status_options().index(task.status))
        due_text = col3.text_input("截止日期", value=task.due_date or "", placeholder="YYYY-MM-DD")
        tag_text = st.text_input("标签", value=", ".join(task.tags))
        col4, col5, col6 = st.columns(3)
        estimated_hours = col4.number_input(
            "预计耗时", min_value=0.0, step=0.5, value=float(task.estimated_hours)
        )
        allocated_hours = col5.number_input(
            "分配耗时", min_value=0.0, step=0.5, value=float(task.allocated_hours)
        )
        actual_text = col6.text_input(
            "实际耗时",
            value="" if task.actual_hours is None else f"{task.actual_hours:g}",
            placeholder="可留空",
        )
        notes = st.text_area("任务备注", value=task.notes, height=80)
        submitted = st.form_submit_button("保存任务", use_container_width=True)
        if submitted:
            if not name.strip():
                st.error("任务名称不能为空。")
                return
            try:
                due_date = parse_date_input(due_text)
            except ValueError as exc:
                st.error(str(exc))
                return
            try:
                actual_hours = float(actual_text) if actual_text.strip() else None
            except ValueError:
                st.error("实际耗时应为数字，或留空。")
                return
            service.edit_task(
                task.id,
                project_selector=project.id,
                name=name.strip(),
                description=description.strip(),
                priority=priority,
                due_date=due_date,
                clear_due_date=due_date is None,
                tags=parse_tags(tag_text),
                status=status,
                estimated_hours=estimated_hours,
                allocated_hours=allocated_hours,
                actual_hours=actual_hours,
                clear_actual_hours=actual_hours is None,
                notes=notes,
            )
            set_flash(f"已保存任务：{name.strip()}")
            st.rerun()


def _delete_task_form(service: TrackerService, project: Project, task: Task) -> None:
    with st.expander("删除任务", expanded=False):
        confirm = st.checkbox(f"确认删除：{task.name}")
        if st.button("删除所选任务", type="primary", disabled=not confirm):
            deleted = service.delete_task(task.id, project.id)
            set_flash(f"已删除任务：{deleted.name}")
            st.rerun()


def _import_export_tools(service: TrackerService, project: Project) -> None:
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("##### 导出")
        export_format = st.radio("格式", ["CSV 当前项目任务", "JSON 全量快照"], horizontal=False)
        if st.button("生成导出文件", use_container_width=True):
            export_dir = ROOT_DIR / "exports"
            export_dir.mkdir(parents=True, exist_ok=True)
            if export_format.startswith("CSV"):
                path = export_tasks_csv(service, export_dir / f"{project.id}_tasks.csv", project.id)
                mime = "text/csv"
            else:
                path = export_json(service, export_dir / "tracker_snapshot.json")
                mime = "application/json"
            st.session_state["task_export_path"] = str(path)
            st.session_state["task_export_mime"] = mime
            set_flash(f"已生成导出文件：{path.name}")
            st.rerun()

        export_path = st.session_state.get("task_export_path")
        if export_path:
            path = Path(export_path)
            if not path.is_absolute():
                path = ROOT_DIR / path
            if path.exists():
                with path.open("rb") as handle:
                    st.download_button(
                        "下载导出文件",
                        data=handle.read(),
                        file_name=path.name,
                        mime=st.session_state.get("task_export_mime", "application/octet-stream"),
                        use_container_width=True,
                    )

    with col2:
        st.markdown("##### 导入")
        upload = st.file_uploader("导入 CSV 到当前项目", type=["csv"])
        if upload is not None:
            if st.button("导入 CSV", use_container_width=True):
                import_dir = ROOT_DIR / "exports"
                import_dir.mkdir(parents=True, exist_ok=True)
                path = import_dir / "ui_import_tasks.csv"
                path.write_bytes(upload.getvalue())
                imported = import_tasks_csv(service, path, project.id)
                set_flash(f"已导入 {len(imported)} 个任务。")
                st.rerun()
