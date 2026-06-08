from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from tracker.models import Project
from tracker.services import TrackerService
from ui.common import set_flash


def render(service: TrackerService, project: Project) -> None:
    st.subheader("每日反思")
    tasks = service.tasks_for_project(project.id)
    task_options = {f"{task.name} · {task.id[-6:]}": task.id for task in tasks}

    with st.form("reflection_form"):
        reflection_date = st.date_input("日期", value=date.today())
        completed = st.multiselect("今日完成任务", list(task_options.keys()))
        summary = st.text_area("今天完成了什么", height=90)
        reasons = st.text_area("完成/未完成原因", height=90)
        blockers = st.text_area("阻碍或风险", height=90)
        tomorrow_plan = st.text_area("明日计划", height=90)
        submitted = st.form_submit_button("保存反思", use_container_width=True)
        if submitted:
            if not summary.strip():
                st.error("请至少填写今天完成了什么。")
                return
            service.record_reflection(
                summary=summary.strip(),
                reasons=reasons.strip(),
                blockers=blockers.strip(),
                tomorrow_plan=tomorrow_plan.strip(),
                completed_tasks=[task_options[label] for label in completed],
                reflection_date=reflection_date,
                project_selector=project.id,
            )
            set_flash("已保存每日反思。")
            st.rerun()

    st.markdown("#### 历史反思")
    reflections = sorted(
        service.reflections_for_project(project.id),
        key=lambda item: item.date,
        reverse=True,
    )
    if not reflections:
        st.info("当前项目还没有反思记录。")
        return

    rows = []
    task_name_by_id = {task.id: task.name for task in tasks}
    for reflection in reflections:
        rows.append(
            {
                "日期": reflection.date,
                "完成任务": ", ".join(
                    task_name_by_id.get(task_id, task_id) for task_id in reflection.completed_task_ids
                ),
                "完成情况": reflection.summary,
                "原因": reflection.reasons,
                "阻碍": reflection.blockers,
                "明日计划": reflection.tomorrow_plan,
            }
        )
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    selected_date = st.selectbox("按日期查看", [reflection.date for reflection in reflections])
    selected = next(reflection for reflection in reflections if reflection.date == selected_date)
    st.markdown(f"##### {selected.date}")
    st.write(selected.summary or "-")
    st.caption("原因")
    st.write(selected.reasons or "-")
    st.caption("阻碍")
    st.write(selected.blockers or "-")
    st.caption("明日计划")
    st.write(selected.tomorrow_plan or "-")
