"""FRC-7 (CAT-1 002-checkpoint): null is a valid clear for nullable alert state.

002's categoryError is useState<null | "empty" | "duplicate" | "save">(null);
clearAlerts() calls setCategoryError(null). The FRC-4 fix accepted only
false/""/'' as clears, so six handlers false-blocked again. A setter called
with null restores the initial (no-error) state — a genuine clear.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.announcements import check_file

NULLABLE_ALERT = '''
export default function App() {
  const [rejected, setRejected] = useState(false);
  const [categoryError, setCategoryError] = useState<null | "empty" | "duplicate">(null);
  const [tasks, setTasks] = useState([]);
  const [announcement, setAnnouncement] = useState("");
  function clearAlerts() {
    setRejected(false);
    setCategoryError(null);
  }
  function handleDelete(id: string) {
    try {
      const result = deleteTask(id);
      setTasks(result.tasks);
      clearAlerts();
      setAnnouncement(`Deleted.`);
    } catch {
      setRejected(false);
      setCategoryError("save");
    }
  }
  return (
    <div>
      <p role="status" aria-live="polite">{announcement}</p>
      <p role={rejected || categoryError ? "alert" : undefined}>{hint}</p>
    </div>
  );
}
'''


def test_null_clear_via_helper_passes(tmp_path):
    p = tmp_path / "App.tsx"; p.write_text(NULLABLE_ALERT)
    r = check_file(p)
    assert r.passed, r.named_failures()


def test_null_clear_direct_passes(tmp_path):
    p = tmp_path / "App.tsx"
    p.write_text(NULLABLE_ALERT.replace(
        "      clearAlerts();\n      setAnnouncement",
        "      setRejected(false);\n      setCategoryError(null);\n      setAnnouncement"))
    r = check_file(p)
    assert r.passed, r.named_failures()


def test_missing_null_clear_still_flagged(tmp_path):
    # success path clears rejected but NOT categoryError — stale alert survives.
    p = tmp_path / "App.tsx"
    p.write_text(NULLABLE_ALERT.replace(
        "      clearAlerts();\n      setAnnouncement",
        "      setRejected(false);\n      setAnnouncement"))
    r = check_file(p)
    assert not r.passed
    assert any("handleDelete" in f and "categoryError" in f for f in r.failures)


def test_setting_error_value_is_not_a_clear(tmp_path):
    # setCategoryError("save") on the success path is the OPPOSITE of a clear.
    p = tmp_path / "App.tsx"
    p.write_text(NULLABLE_ALERT.replace(
        "      clearAlerts();\n      setAnnouncement",
        '      setRejected(false);\n      setCategoryError("save");\n      setAnnouncement'))
    r = check_file(p)
    assert not r.passed
    assert any("handleDelete" in f and "categoryError" in f for f in r.failures)


def test_real_cat1_002_app_passes():
    wt = Path.home() / ".hermes/cache/scratch/wt-cat1-002-checkpoint/src/App.tsx"
    if not wt.exists():
        import pytest
        pytest.skip("CAT-1 002 worktree not present on this host")
    r = check_file(wt)
    stale = [f for f in r.failures if "stale" in f]
    assert not stale, f"null-clear false blockers remain: {stale}"
