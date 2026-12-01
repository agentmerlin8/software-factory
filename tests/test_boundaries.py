"""Boundary-check tests — the REAL round-3 crash regression."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.boundaries import check_file, check_tree


DEFECTIVE = '''
export function loadTasks(): Task[] {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as Task[]) : [];
  } catch {
    return [];
  }
}
'''

FIXED = '''
export function isTask(value: unknown): value is Task {
  if (typeof value !== "object" || value === null) return false;
  const t = value as Record<string, unknown>;
  return typeof t.id === "string" && typeof t.title === "string";
}
export function loadTasks(): Task[] {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    const out: Task[] = [];
    for (const entry of parsed) {
      if (!isTask(entry)) continue;
      out.push(entry);
    }
    return out;
  } catch {
    return [];
  }
}
'''


def test_defective_container_only_cast_is_flagged(tmp_path):
    p = tmp_path / "store.ts"
    p.write_text(DEFECTIVE)
    r = check_file(p)
    assert not r.passed
    assert "validate ELEMENTS" in r.named_failures()


def test_element_validated_version_passes(tmp_path):
    p = tmp_path / "store.ts"
    p.write_text(FIXED)
    assert check_file(p).passed


def test_no_parse_boundary_is_clean(tmp_path):
    p = tmp_path / "pure.ts"
    p.write_text("export const add = (a: number, b: number) => a + b;\n")
    assert check_file(p).passed


def test_test_files_are_skipped(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "store.test.ts").write_text(DEFECTIVE)
    assert check_tree(tmp_path).passed


def test_real_prefix_store_is_flagged(historical_file):
    """The actual pre-fix store.ts from commit 0ceb1d2."""
    p = historical_file("0ceb1d2", "src/store.ts")
    assert not check_file(p).passed


def test_real_fixed_store_passes(historical_file, fixed_revision):
    r = check_file(historical_file(fixed_revision, "src/store.ts"))
    assert r.passed, r.named_failures()