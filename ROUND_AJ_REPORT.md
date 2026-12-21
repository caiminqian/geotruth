# Round AJ — POUR_OUTLINE_NOT_FULLY_ENCLOSED thin-kind mutation round

Baseline: `57e433e`. Scope: `src/geotruth/check3.py:572`
(`POUR_OUTLINE_NOT_FULLY_ENCLOSED`, disposition rule) only. No source change
was needed.

## Step 1 — baseline
- Read `tests/test_disposition.py` lines 1-95 and
  `src/geotruth/check3.py` lines 500-580.
- `python3 tests/test_disposition.py` -> `15 disposition tests passed`, rc=0.

## Step 2 — reachability and mutation evidence
Temp script `/tmp/aj_mutation.py` (repo/src/fixtures untouched):
- `scan_elements` base: POUR `GND` 100x100 vs crossing LINE `NET` width 4
  yields `FOREIGN_NET_SHORT` HARD, `MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE`
  (multi_label True, pour_unresolved True). Any foreign-net LINE touching or
  crossing the POUR is co-island with it and contributes two net labels
  (GND+NET), so `multi_label` is always True. Same-net crossing produces no
  finding; label changes keep the combined rule. Thus the pure
  `pour_unresolved` branch is unreachable via `scan_elements`; it is reached
  directly at the `annotate_dispositions` level with island evidence absent.
- Annotate-level constructed finding (POUR/LINE, `containment_margin=None`,
  `clearance=0.0`): HARD, `POUR_OUTLINE_NOT_FULLY_ENCLOSED`,
  `pour_outline_unresolved=True`, `multi_label_island=False`.
- Broken variant `containment_margin=2.0`: rule changes to
  `FOREIGN_NET_GEOMETRIC_CONTACT_OR_SPACING` (`pour_unresolved=False`).
- Broken variant with touching LINE element added (island evidence present):
  `multi_label_island=True`, rule changes to
  `MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE`.
- Output: `MUTATION_EVIDENCE_OK` (rc=0). Rule matches branch logic; no defect.

## Step 3 — regression test added
In `tests/test_disposition.py`:
- Added `test_pour_outline_not_fully_enclosed_exact_kind_severity_detail_and_message`,
  exercising the branch at annotate level with island evidence absent and
  asserting exact kind (`FOREIGN_NET_SHORT`), level/severity (`HARD`), full
  exact `detail` dict (including `disposition_rule:
  POUR_OUTLINE_NOT_FULLY_ENCLOSED`, `disposition:
  pour_outline_unresolved_review`) and exact message.
- Registered in `__main__`; runner count updated `15 -> 16`.
- `python3 tests/test_disposition.py` -> `16 disposition tests passed`, rc=0.
- Full suite not run (coordinator verifies). Commit: `743d637`
  (author `caiminqian <caiminqian@gmail.com>`).

## Next queue
1. `SAME_NET_DISCONNECTED_ISLANDS` (`src/geotruth/check1.py:238`) — has exact
   kind/detail but only a substring message check; tighten to exact message.
2. Next thin kind lacking exact-kind regression: none remaining in
   check1-check4 (all finding kinds have dedicated exact tests once
   `SAME_NET_DISCONNECTED_ISLANDS` message is tightened).

Counts: disposition tests 15 -> 16; total disposition rules 5; rules with exact
regression 5/5 after this round.
