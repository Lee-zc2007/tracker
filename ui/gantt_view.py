from __future__ import annotations

from pathlib import Path

import streamlit as st

from tracker.models import Project
from tracker.services import TrackerService
from tracker.views import export_gantt
from ui.common import ROOT_DIR, task_dataframe


def render(service: TrackerService, project: Project) -> None:
    st.subheader("甘特图")
    if not project.show_gantt:
        st.warning("当前项目隐藏了甘特图区域，可在左侧“编辑当前项目”中开启。")
        return

    tasks = service.tasks_for_project(project.id)
    if not tasks:
        st.info("当前项目还没有任务，创建任务后即可生成甘特图。")
        return

    output = ROOT_DIR / "exports" / f"ui_gantt_{project.id}.png"
    try:
        path = export_gantt(project, tasks, output)
    except Exception as exc:
        st.error(f"生成甘特图失败：{exc}")
        st.dataframe(task_dataframe(tasks), use_container_width=True, hide_index=True)
        return

    st.image(str(path), use_container_width=True)
    with Path(path).open("rb") as handle:
        st.download_button(
            "下载甘特图 PNG",
            data=handle.read(),
            file_name=Path(path).name,
            mime="image/png",
            use_container_width=True,
        )
    st.dataframe(task_dataframe(tasks), use_container_width=True, hide_index=True)
