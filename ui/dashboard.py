from __future__ import annotations

from collections import Counter

import pandas as pd
import plotly.express as px
import streamlit as st

from tracker.models import Project
from tracker.services import TrackerService
from ui.common import overdue_tasks, task_dataframe, upcoming_tasks


def render(service: TrackerService, project: Project) -> None:
    st.subheader("Dashboard")
    tasks = service.tasks_for_project(project.id)
    done = sum(1 for task in tasks if task.status == "done")
    total = len(tasks)
    completion_rate = done / total if total else 0.0
    overdue = overdue_tasks(tasks)
    upcoming = upcoming_tasks(tasks, days=7)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("任务完成率", f"{completion_rate * 100:.1f}%")
    col2.metric("任务总数", total)
    col3.metric("逾期任务", len(overdue))
    col4.metric("7 天内到期", len(upcoming))
    st.progress(completion_rate)

    left, right = st.columns([1, 1])
    with left:
        st.markdown("#### 当前项目状态")
        status_counts = Counter(task.status for task in tasks)
        status_frame = pd.DataFrame(
            [{"状态": status, "数量": count} for status, count in status_counts.items()]
        )
        if status_frame.empty:
            st.info("当前项目还没有任务。")
        else:
            fig = px.bar(status_frame, x="状态", y="数量", text="数量")
            fig.update_layout(height=320, margin=dict(l=10, r=10, t=20, b=10))
            st.plotly_chart(fig, use_container_width=True)

    with right:
        st.markdown("#### 标签统计")
        tag_stats = service.tag_statistics(project.id)
        if tag_stats:
            frame = pd.DataFrame(tag_stats)
            frame["completion_rate"] = (frame["completion_rate"] * 100).round(1)
            st.dataframe(
                frame.rename(
                    columns={
                        "tag": "标签",
                        "total_tasks": "任务数量",
                        "completed_tasks": "已完成",
                        "completion_rate": "完成率 %",
                        "average_completion_hours": "平均完成时间",
                        "average_allocated_hours": "平均分配时间",
                        "average_estimated_hours": "平均预计时间",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("暂无标签数据。")

    st.markdown("#### 风险任务")
    risk_rows = task_dataframe([*overdue, *upcoming])
    if risk_rows.empty:
        st.success("当前没有逾期或 7 天内即将到期的未完成任务。")
    else:
        st.dataframe(risk_rows, use_container_width=True, hide_index=True)

    st.markdown("#### 多项目总览")
    overview = []
    for item in service.list_projects():
        project_tasks = service.tasks_for_project(item.id)
        project_total = len(project_tasks)
        project_done = sum(1 for task in project_tasks if task.status == "done")
        overview.append(
            {
                "项目": item.name,
                "任务数": project_total,
                "完成率 %": round((project_done / project_total) * 100, 1) if project_total else 0.0,
                "逾期": len(overdue_tasks(project_tasks)),
                "7 天内到期": len(upcoming_tasks(project_tasks, days=7)),
                "分配小时": round(sum(task.allocated_hours for task in project_tasks), 2),
                "实际小时": round(sum(task.actual_hours or 0 for task in project_tasks), 2),
            }
        )
    st.dataframe(pd.DataFrame(overview), use_container_width=True, hide_index=True)
