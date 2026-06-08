from __future__ import annotations

from collections import defaultdict
from datetime import date

import pandas as pd
import streamlit as st

from tracker.models import Project, parse_date
from tracker.services import TrackerService
from tracker.views import render_calendar, task_window


def render(service: TrackerService, project: Project) -> None:
    st.subheader("日历视图")
    if not project.show_calendar:
        st.warning("当前项目隐藏了日历区域，可在左侧“编辑当前项目”中开启。")
        return

    tasks = service.tasks_for_project(project.id)
    col1, col2 = st.columns(2)
    year = col1.number_input("年份", min_value=2000, max_value=2100, value=date.today().year)
    month = col2.number_input("月份", min_value=1, max_value=12, value=date.today().month)
    st.code(render_calendar(project, tasks, int(year), int(month)), language="text")

    st.markdown("#### 按截止日期分组")
    grouped = defaultdict(list)
    for task in tasks:
        if task.due_date:
            grouped[task.due_date].append(task)
    if not grouped:
        st.info("当前项目没有设置截止日期的任务。")
    else:
        rows = []
        for due_date, due_tasks in sorted(grouped.items()):
            for task in due_tasks:
                start, end = task_window(task)
                rows.append(
                    {
                        "截止日期": due_date,
                        "任务": task.name,
                        "状态": task.status,
                        "优先级": task.priority,
                        "计划开始": start.isoformat(),
                        "计划结束": end.isoformat(),
                        "分配小时": task.allocated_hours,
                        "标签": ", ".join(task.tags),
                    }
                )
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    st.markdown("#### 计划时间窗口")
    windows = []
    for task in tasks:
        start, end = task_window(task)
        windows.append(
            {
                "任务": task.name,
                "开始": start.isoformat(),
                "结束": end.isoformat(),
                "截止日期": task.due_date or "",
                "状态": task.status,
            }
        )
    if windows:
        st.dataframe(pd.DataFrame(windows), use_container_width=True, hide_index=True)
