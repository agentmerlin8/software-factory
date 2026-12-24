"""FRC-9 regression: standalone boundary guard mutants must stay parseable.

CAT-1 003-contracts exposed the class: `if (!isCategory(entry)) continue;`
has no `|| ` tail, so deleting just the guard call left `if () continue;` —
a parse error. Every claim run then reported counts=None → the gate returned
inconclusive regardless of test quality, and no test-side fix could pass it.

Fix: _discover_boundary_guards deletes the WHOLE standalone if-statement
(continue/return/break), which is semantically the guard removed and stays
parseable. These tests pin both shapes; the ||-compound shape must not change.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.mutation import _discover_boundary_guards

STANDALONE = '''
export function readCategoriesStrict() {
  const parsed = JSON.parse(raw);
  const out = [];
  for (const entry of parsed) {
    if (!isCategory(entry)) continue;
    const name = entry.name.trim();
    out.push({ id: entry.id, name });
  }
  return out;
}
'''

STANDALONE_RETURN = '''
function load(parsed) {
  for (const item of parsed) {
    if (!valid(item)) return;
    use(item);
  }
}
'''

COMPOUND = '''
export function loadTasks() {
  const parsed = JSON.parse(raw);
  for (const entry of parsed) {
    if (!isTask(entry) || seen.has(entry.id)) continue;
    tasks.push(entry);
  }
}
'''

NOT_A_STATEMENT = '''
function f(parsed) {
  for (const entry of parsed) {
    const ok = !isTask(entry) ? null : entry;
    if (ok) tasks.push(ok);
  }
}
'''


def test_standalone_continue_guard_deletes_whole_statement(tmp_path):
    p = tmp_path / "store.ts"
    p.write_text(STANDALONE, encoding="utf-8")
    sites = _discover_boundary_guards(tmp_path, ["store.ts"])
    assert len(sites) == 1
    path, text, start, end, label = sites[0]
    assert label == "!isCategory(entry)"
    mutant = text[:start] + text[end:]
    # parseable: no empty if, no dangling continue
    assert "if ()" not in mutant
    assert "!isCategory(entry)" not in mutant
    assert "const name = entry.name.trim();" in mutant
    # the loop body still has its remaining statements and braces balance
    assert mutant.count("{") == mutant.count("}")


def test_standalone_return_guard_deletes_whole_statement(tmp_path):
    p = tmp_path / "store.ts"
    p.write_text(STANDALONE_RETURN, encoding="utf-8")
    sites = _discover_boundary_guards(tmp_path, ["store.ts"])
    assert len(sites) == 1
    _, text, start, end, label = sites[0]
    assert label == "!valid(item)"
    mutant = text[:start] + text[end:]
    assert "if ()" not in mutant
    assert "use(item);" in mutant


def test_compound_guard_shape_unchanged(tmp_path):
    # The pre-existing ||-swallow behavior must not regress: deleting the
    # call plus its || tail leaves the sibling clause as the condition.
    p = tmp_path / "store.ts"
    p.write_text(COMPOUND, encoding="utf-8")
    sites = _discover_boundary_guards(tmp_path, ["store.ts"])
    assert len(sites) == 1
    _, text, start, end, label = sites[0]
    assert label == "!isTask(entry)"
    mutant = text[:start] + text[end:]
    assert "if (seen.has(entry.id)) continue;" in mutant


def test_non_statement_guard_call_not_whole_line_deleted(tmp_path):
    # A guard call inside a ternary is not a standalone if-statement; the
    # deletion must stay call-scoped (no statement swallow).
    p = tmp_path / "store.ts"
    p.write_text(NOT_A_STATEMENT, encoding="utf-8")
    sites = _discover_boundary_guards(tmp_path, ["store.ts"])
    assert len(sites) == 1
    _, text, start, end, label = sites[0]
    mutant = text[:start] + text[end:]
    assert "const ok = " in mutant
    assert "? null : entry;" in mutant
