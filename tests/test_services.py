from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tracker.services import TrackerService, estimate_task_hours
from tracker.storage import TrackerStore


class TrackerServiceTests(unittest.TestCase):
    def make_service(self) -> TrackerService:
        self.tempdir = TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        store = TrackerStore(Path(self.tempdir.name) / "tracker.json")
        return TrackerService(store)

    def test_estimate_increases_for_urgent_priority(self) -> None:
        medium = estimate_task_hours(priority="medium", description="simple")
        urgent = estimate_task_hours(priority="urgent", description="simple")
        self.assertGreater(urgent, medium)

    def test_projects_keep_tasks_isolated(self) -> None:
        service = self.make_service()
        alpha = service.create_project("Alpha")
        beta = service.create_project("Beta")
        service.create_task("Alpha task", project_selector=alpha.id)
        service.create_task("Beta task", project_selector=beta.id)

        alpha_tasks = service.tasks_for_project(alpha.id)
        beta_tasks = service.tasks_for_project(beta.id)

        self.assertEqual([task.name for task in alpha_tasks], ["Alpha task"])
        self.assertEqual([task.name for task in beta_tasks], ["Beta task"])

    def test_tag_statistics_completion_rate(self) -> None:
        service = self.make_service()
        project = service.create_project("Stats")
        service.create_task("Done docs", project_selector=project.id, tags="docs", allocated_hours=2)
        service.complete_task("Done docs", project_selector=project.id, actual_hours=1.5)
        service.create_task("Todo docs", project_selector=project.id, tags="docs", allocated_hours=3)

        stats = service.tag_statistics(project.id)
        docs = next(row for row in stats if row["tag"] == "docs")

        self.assertEqual(docs["total_tasks"], 2)
        self.assertEqual(docs["completed_tasks"], 1)
        self.assertAlmostEqual(float(docs["completion_rate"]), 0.5)

    def test_delete_task_removes_reflection_references(self) -> None:
        service = self.make_service()
        project = service.create_project("Cleanup")
        task = service.create_task("Temporary task", project_selector=project.id)
        service.record_reflection(
            summary="Done",
            completed_tasks=[task.id],
            project_selector=project.id,
        )

        deleted = service.delete_task(task.id, project.id)
        reflections = service.reflections_for_project(project.id)

        self.assertEqual(deleted.id, task.id)
        self.assertEqual(service.tasks_for_project(project.id), [])
        self.assertEqual(reflections[0].completed_task_ids, [])

    def test_reflection_keeps_tomorrow_plan(self) -> None:
        service = self.make_service()
        project = service.create_project("Reflect")
        service.record_reflection(
            summary="Reviewed progress",
            tomorrow_plan="Start dashboard polish",
            project_selector=project.id,
        )

        reflections = service.reflections_for_project(project.id)

        self.assertEqual(reflections[0].tomorrow_plan, "Start dashboard polish")


if __name__ == "__main__":
    unittest.main()
