from __future__ import annotations

from datetime import date
from pathlib import Path

import streamlit as st

from tracker.models import Project
from tracker.reports import auto_generate_weekly_reports, generate_weekly_report
from tracker.services import TrackerService
from ui.common import ROOT_DIR, set_flash


def render(service: TrackerService, project: Project) -> None:
    st.subheader("每周报告")
    reference_date = st.date_input("周报参考日期", value=date.today())
    output_dir = ROOT_DIR / "reports"

    col1, col2 = st.columns(2)
    if col1.button("生成当前项目周报", use_container_width=True):
        path = _generate_project_report(service, project, reference_date, output_dir)
        set_flash(f"已生成周报：{path.name}")
        st.session_state["last_report_path"] = str(path)
        st.rerun()

    if col2.button("自动生成所有项目本周周报", use_container_width=True):
        paths = auto_generate_weekly_reports(service, output_dir, reference_date)
        if paths:
            set_flash(f"已生成 {len(paths)} 份周报。")
            st.session_state["last_report_path"] = str(paths[-1])
        else:
            set_flash("本周周报已经是最新。")
        st.rerun()

    last_path = st.session_state.get("last_report_path")
    if not last_path:
        st.info("点击上方按钮生成周报后，会在这里展示报告内容。")
        return

    report_path = Path(last_path)
    if not report_path.is_absolute():
        report_path = ROOT_DIR / report_path
    if not report_path.exists():
        st.warning("上次生成的报告文件不存在，请重新生成。")
        return

    content = report_path.read_text(encoding="utf-8")
    st.markdown("#### 报告预览")
    st.markdown(content)

    export_format = st.radio("导出格式", ["Markdown", "TXT"], horizontal=True)
    file_name = report_path.with_suffix(".txt" if export_format == "TXT" else ".md").name
    mime = "text/plain" if export_format == "TXT" else "text/markdown"
    st.download_button(
        "下载报告",
        data=content,
        file_name=file_name,
        mime=mime,
        use_container_width=True,
    )


def _generate_project_report(service: TrackerService, project: Project, reference_date: date, output_dir):
    reflections = service.reflections_for_project(project.id)
    return generate_weekly_report(
        project=project,
        tasks=service.tasks_for_project(project.id),
        reflections=reflections,
        tag_stats=service.tag_statistics(project.id),
        output_dir=output_dir,
        reference_date=reference_date,
    )
