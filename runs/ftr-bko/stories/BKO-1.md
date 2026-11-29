# BKO-1 — Announcement gate scoping: per-alert guards & StorageEvent exclusion (OWN-1)

**Issue:** #14 · **Feature:** #13 (`FTR-BKO`)


## Acceptance criteria
1. Passive cross-tab storage synchronization handlers in `factory/announcements.py` — functions accepting a `StorageEvent` parameter or wired solely to `addEventListener("storage", ...)` that reconcile state via `setTasks` without calling persisted store-write seams (`addTask`, `saveTasks`, `deleteTask`, `removeTask`, `toggleTask`, `updateTask`, `saveFilter`, `clearTasks`) — are excluded from user-mutation stale-alert checks.
2. Conditional assertive alert flags (`role={cond ? "alert" : ...}`) are scoped per JSX alert element: when an alert element is enclosed in a conditional mount guard (such as `{editingId === task.id && (...)}` or `{editingId !== null && (...)}`), only mutation handlers that operate within or leave that guard mounted are required to clear its local flags, whereas top-level unguarded shared conditional alerts continue to require clearing across all user-mutation success paths.
3. When `check_file` encounters an unreadable, missing, or invalid UTF-8 source file on disk, it fails closed (`AnnouncementResult(passed=False, ...)`) with a named `<filename>: unreadable/decode failure` diagnostic instead of raising an unhandled exception.
4. All existing `TOD-1..5` announcement and stale-alert-flag checks continue to fail on genuine unannounced mutations and un-cleared top-level shared alert flags.
5. Regression tests cover the `G2-ARM-6` passive `StorageEvent` reconciliation handler, the `G2-ARM-3` row-scoped inline edit conditional alert, top-level shared alert flag failure, and unreadable-file fail-closed handling, verified red before the fix and green after.

## Manifest (files you may touch)
- `factory/announcements.py`
- `tests/test_announcements_scoping.py`

## Design slice
- Separate persisted store-mutation calls (`_STORE_MUTATION`: `addTask`, `saveTasks`, `deleteTask`, `removeTask`, `toggleTask`, `updateTask`, `saveFilter`, `clearTasks`) from React state setters (`setTasks`), or explicitly exclude handlers whose signature types `StorageEvent` / whose identifier is bound in `addEventListener("storage", handler)`. Keep `setTasks` treated as a mutation ONLY when no `StorageEvent` / storage-listener binding applies, or verify existing `test_announcements.py` fixtures so zero existing tests regress.
- For `check_stale_alert_flags`, inspect the JSX context enclosing each `_ALERT_FLAG_ROLE` match: if the alert sits inside a conditional guard expression (`{guardVar && ...}` or ternary), extract the guard state identifier(s) and only require handlers that reference/mutate within that active sub-flow (or do not unmount it) to clear those flags; top-level alerts with no enclosing mount guard remain required across all user-mutation handlers.
- Add new tests in `tests/test_announcements_scoping.py` so pre-existing `tests/test_announcements.py` stays 100% untouched (`TESTS_ARE_LOAD_BEARING` discipline).

## Named tests (must exist and pass)
- `test_passive_storage_event_listener_not_flagged_as_stale_alert_mutation`
- `test_row_scoped_inline_edit_alert_does_not_false_fail_unrelated_submit_handler`
- `test_top_level_shared_alert_still_flags_uncleared_mutation_handler`
- `test_unreadable_or_corrupt_utf8_file_fails_closed`

## Definition of done
- `.venv/bin/pytest` passes all existing + new tests (`0` failures).
- Regression tests proven red against `main` `factory/announcements.py` before fix and green after fix.
- Keep the PR small per owner directive: target `<=150` product+visual changed lines (hard `OC-17` gate cap `<=400` lines, `<=6` product files).
- Committed on branch `bko-1`; PR opened with Copilot review requested; human merges.
