from __future__ import annotations

import streamlit as st

from tracker.models import Project
from tracker.services import TrackerService
from ui.common import set_flash


def render(service: TrackerService, project: Project) -> None:
    st.subheader("项目记事区")
    if not project.show_notes:
        st.warning("当前项目隐藏了记事区，可在左侧“编辑当前项目”中开启。")
        return

    with st.form("notes_form"):
        notes = st.text_area(
            "记事区",
            value=project.notes,
            height=420,
            placeholder="记录项目背景、风险、开放问题、会议结论等。",
        )
        col1, col2 = st.columns(2)
        save = col1.form_submit_button("保存记事", use_container_width=True)
        clear = col2.form_submit_button("清空记事", use_container_width=True)
        if save:
            service.update_project(project.id, notes=notes)
            set_flash("已保存记事区。")
            st.rerun()
        if clear:
            service.update_project(project.id, notes="")
            set_flash("已清空记事区。")
            st.rerun()
