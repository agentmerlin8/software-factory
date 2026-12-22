"""FRC-4 (CAT-1 001-baseline): derived alert flags must resolve to state setters.

The gate extracted flag names from `role={alertActive ? "alert" : ...}` and
demanded a literal setAlertActive(false) — but alertActive was a DERIVED const
(rejected || categoryError !== "" || storageFailed) with no setter. All
handlers cleared the underlying flags; the gate false-blocked 6 handlers.
Fix: resolve derived consts to their underlying useState flags (bounded
depth); demand clears for those. A genuinely stale derived flag (underlying
state never cleared on success) must STILL be flagged.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.announcements import check_file

DERIVED_CLEAN = '''
export default function App() {
  const [rejected, setRejected] = useState(false);
  const [storageFailed, setStorageFailed] = useState(false);
  const [tasks, setTasks] = useState([]);
  const [announcement, setAnnouncement] = useState("");
  const alertActive = rejected || storageFailed;
  function handleDelete(id: string) {
    try {
      const result = deleteTask(id);
      setTasks(result.tasks);
      setRejected(false);
      setStorageFailed(false);
      setAnnouncement(`Deleted.`);
    } catch {
      setRejected(false);
      setStorageFailed(true);
    }
  }
  return (
    <div>
      <p role="status" aria-live="polite">{announcement}</p>
      <p role={alertActive ? "alert" : undefined}>{hint}</p>
    </div>
  );
}
'''


def test_derived_flag_cleared_via_underlying_setters_passes(tmp_path):
    p = tmp_path / "App.tsx"; p.write_text(DERIVED_CLEAN)
    r = check_file(p)
    assert r.passed, r.named_failures()


def test_derived_flag_with_stale_underlying_state_still_flagged(tmp_path):
    # success path clears storageFailed but NOT rejected — the derived alert
    # can still survive a successful mutation. Must remain a finding.
    p = tmp_path / "App.tsx"
    p.write_text(DERIVED_CLEAN.replace(
        "      setRejected(false);\n      setStorageFailed(false);\n      setAnnouncement",
        "      setStorageFailed(false);\n      setAnnouncement"))
    r = check_file(p)
    assert not r.passed
    assert any("handleDelete" in f and "rejected" in f for f in r.failures)


def test_derived_flag_never_cleared_anywhere_is_flagged(tmp_path):
    p = tmp_path / "App.tsx"
    p.write_text(DERIVED_CLEAN.replace(
        "      setRejected(false);\n      setStorageFailed(false);\n      setAnnouncement",
        "      setAnnouncement"))
    r = check_file(p)
    assert not r.passed
    assert any("handleDelete" in f for f in r.failures)


def test_nested_derived_flag_resolves(tmp_path):
    # alertActive derives from showError which derives from rejected.
    p = tmp_path / "App.tsx"
    p.write_text(DERIVED_CLEAN.replace(
        "  const alertActive = rejected || storageFailed;",
        "  const showError = rejected || storageFailed;\n  const alertActive = showError;"))
    r = check_file(p)
    assert r.passed, r.named_failures()


def test_real_cat1_app_passes_after_fix():
    """The actual 001-baseline product file (committed b12dc58) — the exact
    false-blocker shape: alertActive = rejected || categoryError !== "" || storageFailed,
    cleared via clearAlerts()/explicit setters on every success path."""
    wt = Path.home() / ".hermes/cache/scratch/wt-cat1-001-baseline/src/App.tsx"
    if not wt.exists():
        import pytest
        pytest.skip("CAT-1 worktree not present on this host")
    r = check_file(wt)
    stale = [f for f in r.failures if "stale" in f or "alertActive" in f]
    assert not stale, f"derived-flag false blockers remain: {stale}"
