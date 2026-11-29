# BKO-2 — Generic git-revert test proof & untouched pre-existing tests gate (ADDY-1)

**Issue:** #15 · **Feature:** #13 (`FTR-BKO`)


## Acceptance criteria
1. `prove_new_tests(workdir, base, test_cmd=None, timeout_s=300)` in `factory/mutation.py` diffs changed non-test product files between `base` and `HEAD`, applies the reverse patch (`git apply -R`) to the working tree, runs the changed/new test files, and ALWAYS restores the exact original working tree in a `finally` block; if the test command exits `0` with the product implementation reverted, it fails with verdict `"test-passed-without-fix"`.
2. `check_untouched_tests(workdir, base, *, allow_existing_test_edits=False)` inspects git diff status against `base` and fails closed whenever any pre-existing tracked test file is modified (`M`), deleted (`D`), or renamed (`R`) while `allow_existing_test_edits` is `False`; newly added test files (`A`) pass cleanly.
3. `gates.pre_review` accepts optional `build_cmd: list[str] | None = None`, `test_cmd: list[str] | None = None`, and `allow_existing_test_edits: bool = False` (defaulting to current `npm run build` and `npx vitest run` when unspecified), and wires both `untouched_tests` and `prove_tests` into the deterministic pre-review gate result.
4. Dirty working trees (`git diff` or `git diff --cached` non-empty before proof), invalid `base` refs, git subprocess errors, or test timeouts fail closed (`passed=False` / verdict `"inconclusive"` or `"misconfigured"`) with named failure reasons and zero leftover reverse-patch edits or temp files on disk.
5. Dedicated tests in `tests/test_prove_and_untouched.py` exercise real temporary git repositories to verify: genuine test killed on revert (`verified`), tautological test surviving revert (`test-passed-without-fix`), modified pre-existing test blocked vs allowed with flag, dirty-tree refusal, and guaranteed tree restoration on failure.

## Manifest (files you may touch)
- `factory/mutation.py`
- `factory/gates.py`
- `tests/test_prove_and_untouched.py`

## Design slice
- Port the proven mechanics of Addy Osmani's `prove-test.sh` into pure Python (`subprocess.run` argv lists, zero shell interpolation) inside `factory/mutation.py`, reusing `pr_size.DiffStat(path, 0, 0).is_test` so test-file classification stays consistent across `pr_size`, `security`, `untouched_tests`, and `prove_new_tests`.
- When a slice changes ONLY docs/config (zero non-test code files or zero test files in `base..HEAD`), `prove_new_tests` skips cleanly with an explicit detail message (matching `boundary_mutants` skip behavior on pure-doc/config slices) while `untouched_tests` still enforces no unapproved edits to existing tests.
- Keep `tests/test_mutation.py` and `tests/test_gates.py` untouched; put all new unit and temp-git integration tests in `tests/test_prove_and_untouched.py`.

## Named tests (must exist and pass)
- `test_prove_new_tests_passes_when_reverted_impl_turns_new_test_red`
- `test_prove_new_tests_fails_when_new_test_passes_without_impl`
- `test_prove_new_tests_restores_working_tree_on_failure_and_refuses_dirty_tree`
- `test_untouched_tests_blocks_modified_existing_test_and_allows_new_test_file`
- `test_pre_review_runs_configurable_pytest_cmd_and_wired_proof_gates`

## Definition of done
- `.venv/bin/pytest` green across the entire suite (`0` failures), AND `prove_new_tests` proves `tests/test_prove_and_untouched.py` itself fails when `factory/mutation.py` / `factory/gates.py` changes are reverted against `main`!
- Keep the PR small per owner directive: target `<=150` product+visual changed lines (hard `OC-17` gate cap `<=400` lines, `<=6` product files).
- Committed on branch `bko-2`; PR opened with Copilot review requested; human merges.
