# Round CT Report

## Baseline

Commit: `90199a7` (docs: add Round CS report)
Tests: `tests/test_disposition.py::test_seeded_foreign_short_is_still_hard`.

## Probe

Two separate processes, byte-identical results, over the 5 seeded `foreign_short` cases (`foreign_short-01`..`05`):

- Relevant finding counts per case: 4 / 2 / 3 / 2 / 2 (total 13).
- All relevant dispositions: `multi_label_island_review` for every finding in every case.
- Detail key count: 29 for each of the 13 findings.

## Change

Edited `tests/test_disposition.py` only (code part, already committed):

- Added `expected_dispositions` and `expected_detail_key_counts` per case; replaced the loose disposition check with exact sorted multiset and sorted detail-key-count pins per case.

## Verification

- `tests/test_disposition.py`: 16 passed (code part independently verified, synced to GitHub; no push).

## Commit

`81797de` test(disposition): pin seeded foreign-short dispositions exactly

## Audit for Round CU

Remaining subset/grouping asserts in `tests/test_disposition.py` and `tests/test_check3.py`:

- CU site: `tests/test_disposition.py:844` and `:851` in `test_seeded_foreign_short_is_still_hard` — `all(finding.level == "HARD" ...)` and `all(finding.detail["disposition"] != DISPOSITION_POUR_ASSUMED_WARN ...)` remain grouping asserts; the relevant-finding filter at `:837-840` is also a set match. CU can pin per-case sorted full detail dicts (or exact per-finding dicts) instead of multiset + `all()`.
- Secondary: `tests/test_check3.py:325` in `test_overlapping_gnd_track_is_foreign_short` and `:486` in `test_near_parallel_wide_tracks_are_short_at_three_mil_centerline` — sorted `(net_a, net_b, clearance)` tuple lists (subset grouping); individual findings nearby already have full-dict pins, so lower value.

## CU Proposal

In `test_seeded_foreign_short_is_still_hard`, replace the two `all()` asserts and the multiset-only pins with exact full-detail dict pins per relevant finding (ordered by sorted detail JSON per case), keeping the counts/level checks. If disposition pinning is judged exhausted after that, next queue item: C check4 all layers (concrete first step: enumerate check4 layer names from `check3.py`/`check4.py` and pin one exact full-detail case per layer).
