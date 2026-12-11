from educosys_claude.tasks.recovery import RecoveryManager
from test_tasks import make_plan
from educosys_claude.tasks.task_store import SQLiteTaskStore


def test_interrupted_task_can_resume_after_store_reopens(tmp_path):
    path = str(tmp_path / 'tasks.db')
    initial = SQLiteTaskStore(path)
    pid = initial.create_project('goal', make_plan([]))
    task_id = initial.get_all_tasks(pid)[0]['id']
    assert initial.claim_task(task_id)
    reopened = SQLiteTaskStore(path)
    assert RecoveryManager(reopened).recover(pid) == 1
    ready = reopened.get_ready_tasks(pid)
    assert ready[0]['id'] == task_id
    assert ready[0]['retry_count'] == 1


def test_crashed_task_with_exhausted_retries_fails(tmp_path):
    store = SQLiteTaskStore(str(tmp_path / 'tasks.db'))
    pid = store.create_project('goal', make_plan([]))
    task_id = store.get_all_tasks(pid)[0]['id']
    assert store.claim_task(task_id)
    with store._conn() as conn:
        conn.execute('UPDATE tasks SET retry_count=max_retries WHERE id=?', (task_id,))
    assert RecoveryManager(store).recover(pid) == 1
    assert store.get_all_tasks(pid)[0]['status'] == 'failed'
