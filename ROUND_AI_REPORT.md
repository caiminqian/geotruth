# Round AI — POUR_FULL_ENCLOSURE_AND_KEEPOUT thin-kind mutation round

Baseline: `afbfb80`. Scope: `src/geotruth/check3.py:561`
(`POUR_FULL_ENCLOSURE_AND_KEEPOUT`) only. No source change was needed.

## Step 1 — baseline
- Read `tests/test_disposition.py` lines 1-60 and 94-145, plus
  `src/geotruth/check3.py` lines 540-580.
- `python3 tests/test_disposition.py` -> `14 disposition tests passed`, rc=0.

## Step 2 — mutation evidence
Temp script in `/tmp/round_ai_mutation.py` (repo untouched for mutation):
- Base fully-enclosed fixture (POUR `GND` 100x100, LINE `NET` y=10 width=4,
  keepout 6): `FOREIGN_NET_SHORT`, level `WARN`, rule
  `POUR_FULL_ENCLOSURE_AND_KEEPOUT`, predicate `keepout_satisfied=True`.
- Break enclosure by extending the line outside the pour (`x=-10`):
  level returns to `HARD`, rule changes to
  `MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE`.
- Break keepout margin (`y=7.999`, margin 5.999 < 6.0):
  level returns to `HARD`, rule changes to
  `MULTI_LABEL_CO_ISLAND_NOT_SAME_NET`.
- Output: `MUTATION_EVIDENCE_OK` (rc=0). No defect found.

## Step 3 — regression test added
In `tests/test_disposition.py`:
- Added `test_pour_full_enclosure_and_keepout_exact_kind_severity_detail_and_message`
  asserting exact kind (`FOREIGN_NET_SHORT`), severity/level (`WARN`), anchor
  (`net=GND`, `x=50.0`, `y=50.0`), exact full `detail` dict (including
  `disposition_rule: POUR_FULL_ENCLOSURE_AND_KEEPOUT`) and exact message.
- Registered it in `__main__`; runner count updated `14 -> 15`.
- `python3 tests/test_disposition.py` -> `15 disposition tests passed`, rc=0.
- Full suite not run (left for coordinator). Commit: `98b8b5b`
  (author `caiminqian <caiminqian@gmail.com>`).

## Next queue
1. `POUR_OUTLINE_NOT_FULLY_ENCLOSED` (`src/geotruth/check3.py:572`) — the only
   remaining disposition rule without an exact kind/severity/detail/message
   regression test.
2. Next thin kind lacking an exact-kind regression: `SAME_NET_DISCONNECTED_ISLANDS`
   (`src/geotruth/check1.py:238`) — currently only checked inside a connectivity
   fixture test without a dedicated exact-message regression.

Counts: disposition tests 14 -> 15; total disposition rules 5; rules with
exact-kind regression 4/5 (after next queue item 1: 5/5).
