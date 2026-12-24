"""FRC-10 regression: derived alert-flag resolution must ignore string prose.

CAT-1 004-contracts-v2: `const alertMessage = rejected ? "Give the task a
name…" : storageFailed ? "Task couldn't be saved…" : categoryError` gated
role={alertMessage ? "alert" : undefined}. The resolver tokenized the MESSAGE
STRINGS and picked up `tasks` (the task-list state) and `categoryId` as
"underlying flags", then demanded every handler clear setTasks(false) — six
false blockers on a correct product. String content is prose, not references.

Fix: _strip_string_literals before tokenizing a derived const's expression.
These tests pin: prose words never become flags; REAL underlying state flags
still resolve (the FRC-4 behavior must not regress); a genuinely stale
underlying flag is still flagged.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.announcements import _resolve_derived_flags, check_stale_alert_flags

PROSE_EXPR = '''
const [tasks, setTasks] = useState([]);
const [rejected, setRejected] = useState(false);
const [storageFailed, setStorageFailed] = useState(false);
const [categoryError, setCategoryError] = useState(null);
const alertMessage = rejected ? "Give the task a name — blank tasks don't count." : storageFailed ? "Task couldn't be saved. Check browser storage and try again." : categoryError;
'''


def test_prose_words_are_not_flags():
    states = {"tasks": "setTasks", "rejected": "setRejected",
              "storageFailed": "setStorageFailed", "categoryError": "setCategoryError"}
    resolved = _resolve_derived_flags({"alertMessage"}, PROSE_EXPR, states)
    assert resolved == {"rejected", "storageFailed", "categoryError"}
    assert "tasks" not in resolved


def test_real_underlying_flags_still_resolve():
    text = '''
const [rejected, setRejected] = useState(false);
const [storageFailed, setStorageFailed] = useState(false);
const alertActive = rejected || storageFailed;
'''
    states = {"rejected": "setRejected", "storageFailed": "setStorageFailed"}
    assert _resolve_derived_flags({"alertActive"}, text, states) == {"rejected", "storageFailed"}


def test_nested_derived_with_prose_resolves():
    text = '''
const [rejected, setRejected] = useState(false);
const [categoryError, setCategoryError] = useState(null);
const inner = rejected ? "task name required" : categoryError;
const alertMessage = inner ? "Tasks could not be saved" : null;
'''
    states = {"rejected": "setRejected", "categoryError": "setCategoryError"}
    resolved = _resolve_derived_flags({"alertMessage"}, text, states)
    assert resolved == {"rejected", "categoryError"}


COMPONENT = '''
export default function App() {
  const [tasks, setTasks] = useState([]);
  const [rejected, setRejected] = useState(false);
  const [storageFailed, setStorageFailed] = useState(false);
  const [categoryError, setCategoryError] = useState(null);
  const alertMessage = rejected ? "Give the task a name — blank tasks don't count." : storageFailed ? "Task couldn't be saved." : categoryError;
  function handleToggle(id) {
    try {
      const result = toggleTask(id);
      setTasks(result.tasks);
      setStorageFailed(false);
      setCategoryError(null);
      setRejected(false);
      setAnnouncement("done");
    } catch {
      setRejected(false);
      setStorageFailed(true);
    }
  }
  return (
    <div>
      <p role={alertMessage ? "alert" : undefined}>{alertMessage}</p>
      <button onClick={() => handleToggle("t1")}>toggle</button>
    </div>
  );
}
'''


def test_no_false_blocker_on_task_list_state():
    failures = check_stale_alert_flags(COMPONENT, "App.tsx")
    assert not any("'tasks'" in f for f in failures), failures


def test_genuinely_stale_flag_still_flagged():
    # success path clears storageFailed but NOT rejected — must still fail.
    text = COMPONENT.replace("      setRejected(false);\n      setAnnouncement", "      setAnnouncement")
    failures = check_stale_alert_flags(text, "App.tsx")
    assert any("'rejected'" in f for f in failures), failures
