from types import SimpleNamespace
import pytest
from educosys_claude.tasks.task_store import SQLiteTaskStore, TaskType


def make_plan(*dependencies):
    tasks = [SimpleNamespace(id=f"task_{i}", title=f"Task {i}", description="Test",
              task_type=TaskType.IMPLEMENT, depends_on=deps, output_files=[], acceptance_criteria=[])
             for i, deps in enumerate(dependencies)]
    return SimpleNamespace(project_name="Test project", tasks=tasks, model_dump_json=lambda: "{}")


@pytest.fixture
def store(tmp_path):
    return SQLiteTaskStore(str(tmp_path / "tasks.db"))


def test_repeated_task_ids_are_project_scoped(store):
    first = store.create_project("first", make_plan([]))
    second = store.create_project("second", make_plan([]))
    assert store.get_all_tasks(first)[0]["id"] != store.get_all_tasks(second)[0]["id"]


@pytest.mark.parametrize("deps", [[['missing']], [['task_0']], [['task_1'], ['task_0']]])
def test_invalid_dependency_graph_rejected(store, deps):
    with pytest.raises(ValueError):
        store.create_project("invalid", make_plan(*deps))
    assert store.get_latest_approved_project() is None


def test_completed_project_remains_visible_in_status(store):
    pid = store.create_project("goal", make_plan([]))
    store.complete_task(store.get_all_tasks(pid)[0]["id"], "done")
    assert store.get_latest_project() == pid


def test_dependency_runs_after_prerequisite_only(store):
    pid = store.create_project("goal", make_plan([], ['task_0']))
    tasks = store.get_all_tasks(pid)
    assert [t["id"] for t in store.get_ready_tasks(pid)] == [tasks[0]["id"]]
    assert store.claim_task(tasks[0]["id"])
    assert not store.claim_task(tasks[0]["id"])
    store.complete_task(tasks[0]["id"], "done")
    assert [t["id"] for t in store.get_ready_tasks(pid)] == [tasks[1]["id"]]


def test_failures_block_descendants(store):
    pid = store.create_project("goal", make_plan([], ['task_0'], ['task_1']))
    first = store.get_all_tasks(pid)[0]["id"]
    for _ in range(3):
        store.fail_task(first, "failure")
    assert store.get_ready_tasks(pid) == []
    assert store.get_progress(pid) == {"failed": 1, "blocked": 2}


def test_completed_project_not_resumed(store):
    pid = store.create_project("goal", make_plan([]))
    assert store.get_latest_approved_project("different goal") is None
    assert store.get_latest_approved_project("goal") == pid
    store.complete_task(store.get_all_tasks(pid)[0]["id"], "done")
    assert store.get_latest_approved_project() is None


def test_missing_or_cross_project_dependency_never_ready(store):
    pid = store.create_project("goal", make_plan([]))
    assert not store._all_deps_done(pid, ['nonexistent'])
    other = store.create_project("other", make_plan([]))
    foreign = store.get_all_tasks(other)[0]["id"]
    store.complete_task(foreign, "done")
    assert not store._all_deps_done(pid, [foreign])
