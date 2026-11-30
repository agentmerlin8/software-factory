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


def test_long_row_scoped_inline_edit_alert_not_slice_limited(tmp_path):
    p = tmp_path / "App.tsx"
    form = "\n".join([
        '        <label htmlFor="edit">Edit</label>',
        '        <input id="edit" value={editDraft} onChange={setEditDraft} />',
        '        <button onClick={handleRename}>Save</button>',
    ] * 80)
    p.write_text(f'''export default function App() {{
  const [editingId, setEditingId] = useState(null);
  const [editRejected, setEditRejected] = useState(false);
  const [editStorageFailed, setEditStorageFailed] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleSubmit() {{
    setTasks([]);
    setAnnouncement("Updated.");
  }}
  function handleRename() {{
    setEditingId(null);
    setEditRejected(false);
    setEditStorageFailed(false);
    setAnnouncement("Renamed.");
  }}
  return (
    <div>
      <p role="status" aria-live="polite">{{announcement}}</p>
      {{editingId === task.id ? (
    <form>
{form}
      <p role={{editRejected || editStorageFailed ? "alert" : undefined}}>error</p>
    </form>
  ) : null}}
    </div>
  );
}}
''')
    r = check_file(p)
    assert r.passed, r.named_failures()


def test_closed_sibling_guard_does_not_mask_top_level_alert(tmp_path):
    p = tmp_path / "App.tsx"
    p.write_text('''export default function App() {
  const [rejected, setRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleDelete(id: string) {
    deleteTask(id);
    setTasks([]);
    setAnnouncement("Deleted.");
  }
  return (
    <div>
      <p role="status" aria-live="polite">{announcement}</p>
      {other && <span>ok</span>}
      <p role={rejected ? "alert" : undefined}>hint</p>
    </div>
  );
}
''')
    r = check_file(p)
    assert not r.passed
    assert any("rejected" in failure for failure in r.failures)


def test_storage_event_handler_with_store_mutation_is_not_passive(tmp_path):
    p = tmp_path / "App.tsx"
    p.write_text('''export default function App() {
  const [tasks, setTasks] = useState([]);
  const [rejected, setRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  useEffect(() => {
    function handleStorage(event: StorageEvent) {
      saveTasks(event.newValue);
      setTasks(event.newValue);
      setAnnouncement("Synced.");
    }
    window.addEventListener("storage", handleStorage);
  }, []);
  return (
    <div>
      <p role="status" aria-live="polite">{announcement}</p>
      <p role={rejected ? "alert" : undefined}>hint</p>
    </div>
  );
}
''')
    r = check_file(p)
    assert not r.passed
    assert any("rejected" in failure for failure in r.failures)


def test_jsx_apostrophe_and_js_escaped_quotes_do_not_break_mount_scope(tmp_path):
    p = tmp_path / "App.tsx"
    p.write_text('''export default function App() {
  const [editingId, setEditingId] = useState(null);
  const [editRejected, setEditRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleSubmit() {
    const msg = 'couldn\\\'t';
    setTasks([]);
    setAnnouncement(msg);
  }
  return (
    <div>
      <p>Task couldn't be saved</p>
      <p role="status" aria-live="polite">{announcement}</p>
      {editingId === task.id && (<p role={editRejected ? "alert" : undefined}>error</p>)}
    </div>
  );
}
''')
    r = check_file(p)
    assert r.passed, r.named_failures()


def test_ternary_alternate_is_unguarded_and_parenthesized_negated_guards_are_scoped(tmp_path):
    alternate = tmp_path / "Alternate.tsx"
    alternate.write_text('''export default function App() {
  const [rejected, setRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleDelete(id: string) {
    deleteTask(id);
    setTasks([]);
    setAnnouncement("Deleted.");
  }
  return (
    <div>
      <p role="status" aria-live="polite">{announcement}</p>
      {isEmpty ? (<p>No tasks</p>) : (<div><p role={rejected ? "alert" : undefined}>hint</p></div>)}
    </div>
  );
}
''')
    r = check_file(alternate)
    assert not r.passed
    assert any("rejected" in failure for failure in r.failures)

    parenthesized = tmp_path / "Parenthesized.tsx"
    parenthesized.write_text('''export default function App() {
  const [editingId, setEditingId] = useState(null);
  const [editRejected, setEditRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleSubmit() {
    addTask(title);
    setTasks([]);
    setAnnouncement("Added.");
  }
  return (
    <div>
      <p role="status" aria-live="polite">{announcement}</p>
      {(editingId !== null) && (<p role={editRejected ? "alert" : undefined}>error</p>)}
      {!isCollapsed && (<p role="status">hint</p>)}
    </div>
  );
}
''')
    r = check_file(parenthesized)
    assert r.passed, r.named_failures()


def test_dual_wired_storage_handler_is_mutation_and_arrow_inline_mutations_count(tmp_path):
    dual = tmp_path / "Dual.tsx"
    dual.write_text('''export default function App() {
  const [rejected, setRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleSync() {
    const nextTasks = loadTasks();
    setTasks(nextTasks);
    setAnnouncement("Refreshed.");
  }
  return (
    <div>
      <p role="status" aria-live="polite">{announcement}</p>
      <p role={rejected ? "alert" : undefined}>hint</p>
      <button onClick={handleSync}>Refresh</button>
      {useEffect(() => window.addEventListener("storage", handleSync), [])}
    </div>
  );
}
''')
    r = check_file(dual)
    assert not r.passed
    assert any("rejected" in failure for failure in r.failures)

    arrow = tmp_path / "Arrow.tsx"
    arrow.write_text('''export default function App() {
  const [tasks, setTasks] = useState([]);
  const handleClear = () => { setTasks([]); };
  return <button onClick={handleClear}>Clear</button>;
}
''')
    r = check_file(arrow)
    assert not r.passed


def test_closed_sibling_and_inline_attribute_lexer_keep_top_level_scoping(tmp_path):
    sibling = tmp_path / "Sibling.tsx"
    sibling.write_text('''export default function App() {
  const [rejected, setRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleDelete(id: string) {
    deleteTask(id);
    setTasks([]);
    setAnnouncement("Deleted.");
  }
  return (
    <div>
      <p role="status" aria-live="polite">{announcement}</p>
      {other && <span>couldn't sync</span>}
      <p role={rejected ? "alert" : undefined}>hint</p>
    </div>
  );
}
''')
    r = check_file(sibling)
    assert not r.passed
    assert any("rejected" in failure for failure in r.failures)

    inline = tmp_path / "Inline.tsx"
    inline.write_text('''export default function App() {
  const [editingId, setEditingId] = useState(null);
  const [editRejected, setEditRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleSubmit() {
    setTasks([]);
    setAnnouncement("Updated.");
  }
  return (
    <div>
      <p role="status" aria-live="polite">{announcement}</p>
      {editingId === task.id && (
        <div>
          <input onChange={(e) => { if (e.target.value.length > 0) setEditDraft(e.target.value); }} />
          <p role={editRejected ? "alert" : undefined}>error</p>
        </div>
      )}
    </div>
  );
}
''')
    r = check_file(inline)
    assert r.passed, r.named_failures()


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


def test_handler_with_comparison_and_early_return_still_requires_alert_clear(tmp_path):
    p = tmp_path / "EarlyReturn.tsx"
    p.write_text('''export default function App() {
  const [rejected, setRejected] = useState(false);
  function handleSubmit(title: string) {
    if (title.length < 1) return;
    addTask(title);
    setTasks([]);
    setAnnouncement("Added.");
  }
  return <><p role="status">ok</p><p role={rejected ? "alert" : undefined}>err</p></>;
}''')
    r = check_file(p)
    assert not r.passed
    assert any("rejected" in failure for failure in r.failures)


def test_arrow_and_inline_storage_event_listeners_are_passive(tmp_path):
    for filename, listener in (
        ("Arrow.tsx", 'const handleStorage = (event: StorageEvent) => { setTasks(loadTasks()); };'),
        ("Inline.tsx", 'window.addEventListener("storage", (event: StorageEvent) => { setTasks(loadTasks()); });'),
    ):
        p = tmp_path / filename
        p.write_text(f'''export default function App() {{
  const [rejected, setRejected] = useState(false);
  {{ {listener} }}
  return <p role={{rejected ? "alert" : undefined}}>err</p>;
}}''')
        assert check_file(p).passed


def test_default_arrow_and_inline_jsx_mutations_require_alert_clear(tmp_path):
    for filename, handler, element in (
        ("Default.tsx", 'const handleDelete = (id: string = "") => { deleteTask(id); setTasks([]); setAnnouncement("Deleted."); };', '<button onClick={handleDelete}>Delete</button>'),
        ("Inline.tsx", "", '<button onClick={() => { deleteTask(id); setTasks([]); setAnnouncement("Deleted."); }}>Delete</button>'),
    ):
        p = tmp_path / filename
        p.write_text(f'''export default function App() {{
  const [rejected, setRejected] = useState(false);
  {handler}
  return <><p role="status">ok</p><p role={{rejected ? "alert" : undefined}}>err</p>{element}</>;
}}''')
        assert not check_file(p).passed


def test_typescript_generics_do_not_hide_row_scoped_alert_guard(tmp_path):
    p = tmp_path / "Generic.tsx"
    p.write_text('''export default function App() {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editRejected, setEditRejected] = useState(false);
  const label = "can't {open";
  function handleSubmit() {
    setTasks([]);
    setAnnouncement("Added.");
  }
  return <><p role="status">ok</p>{editingId === task.id && (<p role={editRejected ? "alert" : undefined}>err</p>)}</>;
}''')
    assert check_file(p).passed


def test_null_or_compound_or_guards_do_not_falsely_unmount_on_falsy_setter(tmp_path):
    null_guard = tmp_path / "NullGuard.tsx"
    null_guard.write_text('''export default function App() {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [rejected, setRejected] = useState(false);
  function handleSave() {
    saveTasks([]);
    setEditingId(null);
    setAnnouncement("Saved.");
  }
  return <><p role="status">ok</p>{editingId === null && (<p role={rejected ? "alert" : undefined}>err</p>)}</>;
}''')
    assert not check_file(null_guard).passed

    or_guard = tmp_path / "OrGuard.tsx"
    or_guard.write_text('''export default function App() {
  const [editingId, setEditingId] = useState<string | null>("1");
  const [creating, setCreating] = useState(true);
  const [editRejected, setEditRejected] = useState(false);
  function handleSave() {
    saveTasks([]);
    setEditingId(null);
    setAnnouncement("Saved.");
  }
  return <><p role="status">ok</p>{(editingId || creating) && (<p role={editRejected ? "alert" : undefined}>err</p>)}</>;
}''')
    assert not check_file(or_guard).passed

    nested_ternary_prop = tmp_path / "NestedProp.tsx"
    nested_ternary_prop.write_text('''export default function App() {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editRejected, setEditRejected] = useState(false);
  function handleSubmit() {
    addTask("x");
    setTasks([]);
    setAnnouncement("Added.");
  }
  return <><p role="status">ok</p>{editingId === task.id ? (<p className={editRejected ? "err" : "ok"} role={editRejected ? "alert" : undefined}>err</p>) : (<span/>)}</>;
}''')
    assert check_file(nested_ternary_prop).passed


def test_copilot_round2_callback_and_guard_edge_cases(tmp_path):
    # 1. Concise inline handler must stop at `}` and NOT borrow sibling button's reset
    sibling_inline = tmp_path / "SiblingInline.tsx"
    sibling_inline.write_text('''export default function App() {
  const [rejected, setRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleOther() { setTasks([]); setRejected(false); setAnnouncement("Ok"); }
  return <div><p role="status">{announcement}</p><p role={rejected ? "alert" : undefined}>err</p><button onClick={() => deleteTask("1")}>Del</button><button onClick={() => setRejected(false)}>Clear</button></div>;
}''')
    assert not check_file(sibling_inline).passed

    # 2. Brace inside string literal in StorageEvent callback must not swallow following handler
    brace_str = tmp_path / "BraceInStorageString.tsx"
    brace_str.write_text('''export default function App() {
  const [tasks, setTasks] = useState([]);
  function handleStorage(event: StorageEvent) {
    if (event.key === "{") setTasks(loadTasks());
  }
  function handleClear() { setTasks([]); }
  window.addEventListener("storage", handleStorage);
  return <button onClick={handleClear}>Clear</button>;
}''')
    assert not check_file(brace_str).passed

    # 3. Multiline addEventListener("storage",\n syncFn) registration
    multiline_reg = tmp_path / "MultilineStorage.tsx"
    multiline_reg.write_text('''export default function App() {
  const [rejected, setRejected] = useState(false);
  function syncFromStorage() { setTasks(loadTasks()); }
  window.addEventListener(
    "storage",
    syncFromStorage
  );
  return <p role={rejected ? "alert" : undefined}>err</p>;
}''')
    assert check_file(multiline_reg).passed

    # 4. Closed descendant .map() inside guarded JSX + strict `editingId !== null` unmount
    descendant_map = tmp_path / "DescendantMap.tsx"
    descendant_map.write_text('''export default function App() {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editRejected, setEditRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleSubmit() { addTask("a"); setTasks([]); setAnnouncement("Added"); }
  function handleSave() { updateTask("1", "b"); setTasks([]); setEditingId(null); setAnnouncement("Saved"); }
  return (
    <div>
      <p role="status">{announcement}</p>
      {editingId !== null && (
        <div>
          <ul>{tasks.map(renderTask)}</ul>
          <button onClick={handleSave}>Save</button>
          <p role={editRejected ? "alert" : undefined}>err</p>
        </div>
      )}
    </div>
  );
}''')
    assert check_file(descendant_map).passed

    # 5. Handler bound inside guarded JSX that neither unmounts nor mentions guard/flag must fail
    subtree_bound = tmp_path / "SubtreeBound.tsx"
    subtree_bound.write_text('''export default function App() {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editRejected, setEditRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleRename() { updateTask("1", "b"); setTasks([]); setAnnouncement("Renamed"); }
  return (
    <div>
      <p role="status">{announcement}</p>
      {editingId === task.id && (
        <form onSubmit={() => handleRename()}>
          <p role={editRejected ? "alert" : undefined}>err</p>
        </form>
      )}
    </div>
  );
}''')
    r_sub = check_file(subtree_bound)
    assert not r_sub.passed
    assert any("handleRename" in f and "editRejected" in f for f in r_sub.failures)


def test_copilot_round3_async_return_types_jsx_ops_and_sound_unmount(tmp_path):
    # 1. Async named arrow & inline async JSX mutation handlers must be caught (4733467275)
    async_mut = tmp_path / "AsyncMut.tsx"
    async_mut.write_text('''export default function App() {
  const [rejected, setRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  const handleDelete = async (id: string): Promise<void> => {
    await deleteTask(id);
    setTasks([]);
    setAnnouncement("Deleted.");
  };
  return <div><p role="status">{announcement}</p><p role={rejected ? "alert" : undefined}>err</p><button onClick={handleDelete}>Del</button></div>;
}''')
    assert not check_file(async_mut).passed

    async_inline = tmp_path / "AsyncInline.tsx"
    async_inline.write_text('''export default function App() {
  const [rejected, setRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  return <div><p role="status">{announcement}</p><p role={rejected ? "alert" : undefined}>err</p><button onClick={async () => { await deleteTask("1"); setAnnouncement("Deleted."); }}>Del</button></div>;
}''')
    assert not check_file(async_inline).passed

    # 2. Return-type annotated StorageEvent function + async inline passive listener (4733467395, 4733467423)
    typed_passive = tmp_path / "TypedPassive.tsx"
    typed_passive.write_text('''export default function App() {
  const [tasks, setTasks] = useState([]);
  function handleStorage(event: StorageEvent): void { setTasks(loadTasks()); }
  window.addEventListener("storage", handleStorage);
  window.addEventListener("storage", async (event: StorageEvent): Promise<void> => { setTasks(loadTasks()); });
  return <ul>{tasks.length}</ul>;
}''')
    assert check_file(typed_passive).passed

    # 3. JSX prose apostrophe in ternary consequent must not hide `:` alternate branch (4733467295)
    prose_ternary = tmp_path / "ProseTernary.tsx"
    prose_ternary.write_text('''export default function App() {
  const [editingId, setEditingId] = useState<string | null>("1");
  const [rejected, setRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleSave() { saveTasks([]); setEditingId(null); setAnnouncement("Saved."); }
  return <div><p role="status">{announcement}</p>{editingId ? (<span>Can't edit</span>) : (<p role={rejected ? "alert" : undefined}>error</p>)}</div>;
}''')
    assert not check_file(prose_ternary).passed

    # 4. Loose equality `editingId == 0` must not exempt `setEditingId(false)` (4733467314)
    loose_eq = tmp_path / "LooseEq.tsx"
    loose_eq.write_text('''export default function App() {
  const [editingId, setEditingId] = useState<any>(0);
  const [editRejected, setEditRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleSave() { saveTasks([]); setEditingId(false); setAnnouncement("Saved."); }
  return <div><p role="status">{announcement}</p>{editingId == 0 && (<p role={editRejected ? "alert" : undefined}>error</p>)}</div>;
}''')
    assert not check_file(loose_eq).passed

    # 5. OR fallback `{editingId && (<span/>) || (<p role=.../>)}` must not inherit AND guard (4733467338)
    or_fallback = tmp_path / "OrFallback.tsx"
    or_fallback.write_text('''export default function App() {
  const [editingId, setEditingId] = useState<string | null>("1");
  const [rejected, setRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleSave() { saveTasks([]); setEditingId(null); setAnnouncement("Saved."); }
  return <div><p role="status">{announcement}</p>{editingId && (<span>Editing</span>) || (<p role={rejected ? "alert" : undefined}>error</p>)}</div>;
}''')
    assert not check_file(or_fallback).passed

    # 6. Conditional unmount `if (!keepEditing) setEditingId(null)` must NOT exempt clearing (4733467370)
    cond_unmount = tmp_path / "CondUnmount.tsx"
    cond_unmount.write_text('''export default function App() {
  const [editingId, setEditingId] = useState<string | null>("1");
  const [editRejected, setEditRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleSave(keepEditing: boolean) {
    updateTask("1", "x");
    setTasks([]);
    if (!keepEditing) setEditingId(null);
    setAnnouncement("Saved.");
  }
  return <div><p role="status">{announcement}</p>{editingId !== null && (<p role={editRejected ? "alert" : undefined}>error</p>)}</div>;
}''')
    assert not check_file(cond_unmount).passed


def test_copilot_round4_outer_parens_typed_arrows_negated_ternary_and_named_inline_storage(tmp_path):
    # 1. Outer parens around entire JSX expression {(editingId !== null && (...))} (4733520903)
    outer_parens = tmp_path / "OuterParens.tsx"
    outer_parens.write_text('''export default function App() {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editRejected, setEditRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleSubmit() { addTask("a"); setTasks([]); setAnnouncement("Added"); }
  return <div><p role="status">{announcement}</p>{(editingId !== null && (<p role={editRejected ? "alert" : undefined}>error</p>))}</div>;
}''')
    assert check_file(outer_parens).passed

    # 2. Variable arrow with function type annotation `const handleDelete: (id: string) => void = ...` (4733520927)
    typed_var_arrow = tmp_path / "TypedVarArrow.tsx"
    typed_var_arrow.write_text('''export default function App() {
  const [rejected, setRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  const handleDelete: (id: string) => void = (id) => {
    deleteTask(id);
    setTasks([]);
    setAnnouncement("Deleted.");
  };
  return <div><p role="status">{announcement}</p><p role={rejected ? "alert" : undefined}>err</p><button onClick={() => handleDelete("1")}>Del</button></div>;
}''')
    assert not check_file(typed_var_arrow).passed

    # 3. Negated/null ternary `{!isCollapsed ? (<p role=.../>) : null}` stays locally scoped (4733520946)
    neg_ternary = tmp_path / "NegTernary.tsx"
    neg_ternary.write_text('''export default function App() {
  const [isCollapsed, setIsCollapsed] = useState(true);
  const [editRejected, setEditRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleSubmit() { addTask("a"); setTasks([]); setAnnouncement("Added"); }
  return <div><p role="status">{announcement}</p>{!isCollapsed ? (<p role={editRejected ? "alert" : undefined}>error</p>) : null}</div>;
}''')
    assert check_file(neg_ternary).passed

    # ...while a handler touching `isCollapsed` without clearing `editRejected` STILL fails (no false unmount):
    neg_ternary_mut = tmp_path / "NegTernaryMut.tsx"
    neg_ternary_mut.write_text('''export default function App() {
  const [isCollapsed, setIsCollapsed] = useState(false);
  const [editRejected, setEditRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleTogglePanel() { saveTasks([]); setIsCollapsed(false); setAnnouncement("Saved"); }
  return <div><p role="status">{announcement}</p>{!isCollapsed ? (<p role={editRejected ? "alert" : undefined}>error</p>) : null}</div>;
}''')
    assert not check_file(neg_ternary_mut).passed

    # 4. Untyped named inline storage listener alongside active mutation & shared alert (4733520968)
    named_inline_storage = tmp_path / "NamedInlineStorage.tsx"
    named_inline_storage.write_text('''export default function App() {
  const [rejected, setRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleSubmit() { addTask("a"); setTasks([]); setRejected(false); setAnnouncement("Added"); }
  window.addEventListener("storage", function handleStorage(event) { setTasks(loadTasks()); });
  return <div><p role="status">{announcement}</p><p role={rejected ? "alert" : undefined}>err</p></div>;
}''')
    assert check_file(named_inline_storage).passed

    # 5. Multiline braceless `if (cond)\n setEditingId(null)`, `{ return }` without `;`, and non-JSX dual `addEventListener("focus", fn)`
    multiline_if = tmp_path / "MultilineIfUnmount.tsx"
    multiline_if.write_text('''export default function App() {
  const [editingId, setEditingId] = useState<string | null>("1");
  const [editRejected, setEditRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleSave(keepOpen: boolean) {
    updateTask("1", "b");
    setTasks([]);
    if (!keepOpen)
      setEditingId(null);
    setAnnouncement("Saved.");
  }
  return <div><p role="status">{announcement}</p>{editingId !== null && (<p role={editRejected ? "alert" : undefined}>err</p>)}</div>;
}''')
    assert not check_file(multiline_if).passed

    braced_return = tmp_path / "BracedReturnUnmount.tsx"
    braced_return.write_text('''export default function App() {
  const [editingId, setEditingId] = useState<string | null>("1");
  const [editRejected, setEditRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleSave(keepOpen: boolean) {
    updateTask("1", "b");
    setTasks([]);
    setAnnouncement("Saved.");
    if (keepOpen) { return }
    setEditingId(null);
  }
  return <div><p role="status">{announcement}</p>{editingId !== null && (<p role={editRejected ? "alert" : undefined}>err</p>)}</div>;
}''')
    assert not check_file(braced_return).passed

    dom_dual = tmp_path / "DomDualStorage.tsx"
    dom_dual.write_text('''export default function App() {
  const [rejected, setRejected] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  function handleSync() { setTasks(loadTasks()); setAnnouncement("Synced"); }
  window.addEventListener("storage", handleSync);
  window.addEventListener("focus", handleSync);
  return <div><p role="status">{announcement}</p><p role={rejected ? "alert" : undefined}>err</p></div>;
}''')
    assert not check_file(dom_dual).passed
