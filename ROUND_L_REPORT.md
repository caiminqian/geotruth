# Round L Report (baseline a425b15)

## Scope
TAIL-only thin-kind regression round for `POLARITY_NET_SUSPECT`.
Steps 1-2 completed by prior run; this round adds the dedicated test and report.
Pure-python `tests/test_check2.py` runner pre-change: 12/12 PASS, rc=0.

## Step 1-2 evidence (prior run, quoted)
- Mutation: D1 pin-number swap (`1`<->`2`) yields error kinds
  `[PIN_FUNCTION_MISMATCH x2, POLARITY_NET_SUSPECT]`.
- Polarity detail:
  `{"designator": "D1", "number": "2", "function": "A", "net": "GND",
  "reason": "anode_on_ground_like_net"}`.
- After temp mutation of D1 pad2 net `GND` -> `N2`, polarity hits drop 1 -> 0
  (`MUTATION_OK`, no src defect; fixture files never edited).

## Step 3: dedicated regression test
- Added `test_polarity_net_suspect_detail_exact_kind_and_fields` in
  `tests/test_check2.py`, reusing `_swap_pin_numbers`/`_write_tmp` on temp copies.
- Asserts exact error-kind sequence
  `["PIN_FUNCTION_MISMATCH", "PIN_FUNCTION_MISMATCH", "POLARITY_NET_SUSPECT"]`,
  exactly one polarity hit, severity `error`, `net == "GND"`, exact `detail` dict
  above, and message text.
- Touched script rerun after addition (all `test_*`): 13/13 PASS, rc=0.
- Commit (test only): `ce1cb9d`
  author `caiminqian <caiminqian@gmail.com>`. No push.
- Full suite intentionally not run; no other changes.

## Next queue
- `PIN_FUNCTION_MISMATCH`

## Coordinator verification (2026-12-21)
- Main+tail concurrent commits duplicated same-named polarity test (shadowing); renamed cathode-on-supply variant, runner now lists K/L tests: check2 14/14 PASS. Full suite 18 scripts rc=0.
