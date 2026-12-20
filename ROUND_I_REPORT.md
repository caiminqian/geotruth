# Round I Report — TAIL3

Baseline: `eeeed73` (docs(round-h): refine Round H TAIL2 pack1 report)
Round I head: `c155a5e` (test(check1): floating wire regression (round I))

## Scope

Round I is a test-only regression round. **No `src/` changes** were made;
`git diff 69a5ac6..HEAD -- src` is empty. The only code-adjacent change is
one new test function in `tests/test_check1.py`, commit `c155a5e`,
`+22` lines, no deletions.

## Change

`tests/test_check1.py::test_floating_wire_detected` clones a WIRE (`id`
`floatwire0000001`) and its LINE (`id` `floatline0000001`, lineGroup
`floatwire0000001`, start `(900, 900)` end `(950, 900)`) into the fixture
lines. The added wire component has neither a pin nor a net label, so
`check_connectivity()` must emit exactly one `FLOATING_WIRE` finding whose
detail carries `wire_ids == ["floatwire0000001"]`.

## Verification (coordinator-verified)

`pytest` is not installed in this environment (`No module named pytest`);
this was expected and no attempt was made to run it.

Instead every test script was run directly:
`PYTHONPATH=src python3 tests/test_X.py`.

- 18 / 18 test scripts exited `rc=0`.
- 160 test functions total (`total_test_defs=160`).
- `test_floating_wire_detected` passes: FLOATING_WIRE is correctly detected
  (1 hit, expected wire id).
- Regression-only: existing tests unchanged and still green; `src/` untouched.
- Work is synced to GitHub at `c155a5e`.

## Kind-coverage audit

All emitted finding kinds in `src/` have at least one test hitting them
(mutation-side coverage: each kind is asserted by kind name in `tests/`).

Thinnest coverage — exactly **1 hit** each:

- `SAME_NET_DISCONNECTED_ISLANDS`
- `PIN_NET_COLLAPSE`
- `POLARITY_NET_SUSPECT`
- `BOM_*` (BOM family)
- `PICKPLACE_*` (pick-and-place family)

## Next queue

Thin kinds are addressed **one per round**, each with a mutation check
(i.e. a positive fixture that proves the detector fires for the right
reason, not just that it returns some finding):

1. **`SAME_NET_DISCONNECTED_ISLANDS`** — first: mutation check on the
   existing fixture (break/perturb the disconnection to confirm the finding
   disappears), then add a dedicated regression test.
2. `PIN_NET_COLLAPSE` — mutation check + test.
3. `POLARITY_NET_SUSPECT` — mutation check + test.
4. `BOM_*` — mutation check + test.
5. `PICKPLACE_*` — mutation check + test.

Constraints unchanged: test/docs rounds only when no defect is reproduced,
no push without approval, and every round reports actual command exit codes.
