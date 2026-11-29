"""BKO-1 scoping regressions for announcement checks."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.announcements import check_file


def test_passive_storage_event_listener_not_flagged_as_stale_alert_mutation(tmp_path):
    p = tmp_path / "App.tsx"
    p.write_text('''
export default function App() {
  const [tasks, setTasks] = useState([]);
  const [rejected, setRejected] = useState(false);
  useEffect(() => {
    function handleStorage(event: StorageEvent) {
      const nextTasks = loadTasks();
      setTasks(nextTasks);
    }
    window.addEventListener("storage", handleStorage);
    return () => window.removeEventListener("storage", handleStorage);
  }, []);
  return <p role={rejected ? "alert" : undefined}>hint</p>;
}
''')
    r = check_file(p)
    assert r.passed, r.named_failures()


def test_row_scoped_inline_edit_alert_does_not_false_fail_unrelated_submit_handler(tmp_path):
    p = tmp_path / "App.tsx"
    p.write_text('''
export default function App() {
  const [editingId, setEditingId] = useState(null);
  const [rejected, setRejected] = useState(false);
  const [storageFailed, setStorageFailed] = useState(false);
  const [editRejected, setEditRejected] = useState(false);
  const [editStorageFailed, setEditStorageFailed] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const task = addTask(title);
    setTasks([task, ...tasks]);
    setRejected(false);
    setStorageFailed(false);
    setAnnouncement(`Added ${task.title}.`);
  }
  function handleRename(id: string) {
    const updated = updateTask(id, editDraft);
    setTasks(updated.tasks);
    setEditingId(null);
    setEditRejected(false);
    setEditStorageFailed(false);
    setRejected(false);
    setStorageFailed(false);
  }
  return (
    <div>
      <p role="status" aria-live="polite">{announcement}</p>
      <p role={rejected || storageFailed ? "alert" : undefined}>{hint}</p>
      {editingId === task.id ? (
        <p role={editRejected || editStorageFailed ? "alert" : undefined}>{editErr}</p>
      ) : null}
    </div>
  );
}
''')
    r = check_file(p)
    assert r.passed, r.named_failures()


def test_top_level_shared_alert_still_flags_uncleared_mutation_handler(tmp_path):
    p = tmp_path / "App.tsx"
    p.write_text('''
export default function App() {
  const [rejected, setRejected] = useState(false);
  const [storageFailed, setStorageFailed] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleDelete(id: string) {
    const result = deleteTask(id);
    setTasks(result.tasks);
    setStorageFailed(false);
  }
  return (
    <div>
      <p role="status" aria-live="polite">{announcement}</p>
      <p role={rejected || storageFailed ? "alert" : undefined}>{hint}</p>
    </div>
  );
}
''')
    r = check_file(p)
    assert not r.passed
    assert any("rejected" in failure for failure in r.failures)


def test_unreadable_or_corrupt_utf8_file_fails_closed(tmp_path):
    missing = tmp_path / "missing.tsx"
    r = check_file(missing)
    assert not r.passed
    assert "missing.tsx: unreadable/decode failure" in r.named_failures()

    corrupt = tmp_path / "corrupt.tsx"
    corrupt.write_bytes(b"\xff\xfe\xfa")
    r = check_file(corrupt)
    assert not r.passed
    assert "corrupt.tsx: unreadable/decode failure" in r.named_failures()
