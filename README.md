# Tracker Progress Agent

Tracker 是一个本地优先的进度管理 Agent。它用 JSON 保存数据，提供命令行操作，支持多项目隔离、任务估时、时间分配、每日反思、标签统计、甘特图、日历视图、周报，以及任务数据导入导出。

## 安装

```powershell
cd E:\project\tracker
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m tracker init
```

## 启动图形界面

```powershell
cd E:\project\tracker
.\.venv\Scripts\Activate.ps1
streamlit run app.py
```

如果还没有初始化数据，也可以直接打开 UI，在左侧点击“载入示例数据”或创建第一个项目。

UI 页面包括：

- Dashboard：查看当前项目完成率、逾期任务、即将到期任务、标签统计，以及多项目总览。
- Tasks：新增、编辑、删除任务，并按状态、优先级、标签、截止日期筛选和排序；支持 CSV 任务导入、CSV 当前项目任务导出和 JSON 全量快照导出。
- Gantt：调用现有甘特图逻辑生成 PNG 并在页面展示。
- Calendar：显示文本日历、按截止日期分组的任务和计划时间窗口。
- Reflections：记录每日完成情况、原因、阻碍和明日计划，并按日期查看历史记录。
- Reports：调用现有周报逻辑生成报告，在 UI 预览，并支持下载 Markdown 或 TXT。
- Notes：每个项目独立的空白记事区，支持保存和清空。

命令行入口仍然保留，后续仍可使用 `python -m tracker ...`。

初始化后，默认数据文件位于 `data/tracker_data.json`。你也可以用 `--data` 指定其他数据文件：

```powershell
python -m tracker --data data/my_tracker.json init
```

## 常用命令

查看项目：

```powershell
python -m tracker project list
python -m tracker project show
```

创建并切换项目：

```powershell
python -m tracker project create "产品发布" --description "发布计划与复盘"
python -m tracker project switch "产品发布"
python -m tracker project edit --notes "这里记录风险、决策和开放问题" --show-notes yes
```

创建任务：

```powershell
python -m tracker task add "完成发布文档" --description "整理安装、迁移与回滚步骤" --priority high --due 2026-06-12 --tags docs,release
```

编辑任务：

```powershell
python -m tracker task edit "完成发布文档" --priority urgent --due 2026-06-10
```

调整时间分配：

```powershell
python -m tracker task allocate "完成发布文档" --hours 6
```

完成任务：

```powershell
python -m tracker task complete "完成发布文档" --actual-hours 5.5 --note "发布步骤已补充回滚方案"
```

记录每日反思：

```powershell
python -m tracker reflect add --summary "完成文档初稿和评审" --reasons "上午集中处理，下午评审反馈较少" --blockers "缺少最终发布窗口" --tasks "完成发布文档"
```

查看标签统计：

```powershell
python -m tracker stats tags
```

生成甘特图：

```powershell
python -m tracker view gantt --output exports/current-gantt.png
```

查看日历：

```powershell
python -m tracker view calendar --month 6 --year 2026
```

生成周报：

```powershell
python -m tracker report weekly --output-dir reports
```

每周自动周报采用“幂等生成”方式：`auto-weekly` 每个项目每个 ISO 周只生成一次报告，适合放到 Windows Task Scheduler、cron 或其他定时器里每天运行。

```powershell
python -m tracker report auto-weekly --output-dir reports
```

导出任务：

```powershell
python -m tracker export --format csv --output exports/tasks.csv
python -m tracker export --format json --output exports/snapshot.json
```

导入任务：

```powershell
python -m tracker import --format csv --input exports/tasks.csv --project "产品发布"
python -m tracker import --format json --input exports/snapshot.json
```

## 功能说明

- 项目管理：创建、切换、编辑项目；每个项目有独立任务、甘特图、日历和记事区。
- 任务管理：任务包含名称、描述、优先级、截止日期、标签、估算时间、分配时间、实际耗时与状态。
- 时间分配：新增任务时会根据优先级、描述复杂度、标签数量和截止日期自动估时，也可手动调整。
- 进度追踪：可输出甘特图 PNG 和文本日历视图。
- 每日反思：按日期记录完成情况、原因和阻碍。
- 标签统计：统计每类任务的总数、完成率、平均完成时间、平均分配时间等。
- 多项目管理：所有任务按 `project_id` 隔离，命令支持 `--project` 指定目标项目。
- 导入导出：支持完整 JSON 快照和任务 CSV。

## 项目结构

```text
tracker/
  README.md
  requirements.txt
  pyproject.toml
  data/
    sample_data.json
  tracker/
    __init__.py
    __main__.py
    cli.py
    imports_exports.py
    models.py
    reports.py
    services.py
    storage.py
    views.py
  tests/
    test_services.py
```

## 测试

```powershell
cd E:\project\tracker
python -m unittest discover -s tests
```

## 扩展方向

- 提醒：在服务层增加 reminder 实体，并把 `report auto-weekly` 的幂等调度模式复用于提醒扫描。
- 排序算法：替换 `services.estimate_task_hours` 或增加 `rank_tasks`，结合截止日期、优先级、阻塞状态和上下文切换成本。
- 界面：当前 CLI 已把业务逻辑隔离在服务层，可后续用 Textual、FastAPI 或 Streamlit 接同一套数据服务。
