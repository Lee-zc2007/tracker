from __future__ import annotations

import streamlit as st

from ui import calendar_view, dashboard, gantt_view, notes, reflections, reports, tasks
from ui.common import get_service, render_sidebar, show_flash


PAGES = {
    "Dashboard": dashboard.render,
    "Tasks": tasks.render,
    "Gantt": gantt_view.render,
    "Calendar": calendar_view.render,
    "Reflections": reflections.render,
    "Reports": reports.render,
    "Notes": notes.render,
}


def main() -> None:
    st.set_page_config(
        page_title="Tracker Progress Agent",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.title("Tracker Progress Agent")

    service = get_service()
    project = render_sidebar(service)
    show_flash()

    page_name = st.sidebar.radio("页面", list(PAGES.keys()), label_visibility="collapsed")
    page = PAGES[page_name]

    if project is None:
        st.info("还没有项目。请在左侧创建第一个项目，或载入示例数据。")
        return

    page(service, project)


if __name__ == "__main__":
    main()
