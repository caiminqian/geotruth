# Round OC report — lt4 ledger distinct-geometry ranking (disclosure)

Baseline `58c8ee9`, code commit `f566303`. Hand-finished after opencode
OC+OC2 died silently with no edits. No push. Pre-existing modified
reports and untracked logs untouched; `tools/foreign_lt4_ledger.py`
not rerun.

## What changed

Option (b) of the task (disclosure only, chosen over reordering):
`foreign_lt4_cluster_ledger` row order is unchanged (findings desc,
then clearance_min, kind_pairs, nets, smallest element key), and no
finding, level, or verdict changes. Each nonzero row now additionally
carries two 1-based ranks:

- `findings_rank` — position in the existing findings-desc order.
- `distinct_geometry_rank` — position under distinct_geometry desc,
  findings desc, then the same clearance_min / kind_pairs / nets /
  element-key tiebreaks (deterministic, input-order independent).

A cluster whose `distinct_geometry_rank` is worse than its
`findings_rank` owes its place to duplicate geometry, not to more
distinct pairs — the duplicate-inflated ranking OB flagged is now
visible per row instead of implicit. Ledger docstring ranking
paragraph updated to match. Reordering (option a) was rejected:
saved-evidence consumers and the corpus-reproduction pin read the
findings order, and rank fields deliver the same disclosure without
rewriting that contract.

## Evidence / exact counts

- New pin `test_lt4_ledger_distinct_geometry_rank_not_duplicate_inflated`
  in `tests/test_check3_dedup.py`: duplicate-inflated cluster
  (4 findings / 2 distinct_geometry, coincident-id duplicates) vs
  genuine cluster (3 / 3). Inflated row stays first
  (`findings_rank` 1) but `distinct_geometry_rank` 2; genuine row
  `findings_rank` 2, `distinct_geometry_rank` 1; reversed input order
  yields the identical ledger.
- `python3 tests/test_check3_dedup.py`: 12 passed (11 baseline + 1 OC).
- `python3 tests/test_check3.py`: 26 passed. Its exact-row ledger pin
  was updated for the two new rank keys (intentional semantics
  addition; values 1/1 and 2/2). The saved-corpus reproduction test
  (125 clusters, distinct_geometry sum 224) passes unmodified.
- Zero case byte-identical: cli `check3` on
  `tests/fixtures/pcb_wired/PCB2.epcb2`, `json.dumps(sort_keys=True)`,
  369 B, sha256
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
  (lt_4_mil = 0, ledger key absent, so rank fields never appear).

## Caveats

Ranks are per-call (per board / per findings set), not a global corpus
ranking; cross-board comparison still needs the saved-evidence pass.
Ties in distinct_geometry are broken by findings desc first, so among
equal-geometry clusters the more duplicate-inflated one ranks higher
on `distinct_geometry_rank` — visible via `duplicate_excess`, but a
reader sorting by that rank alone should still check it. Live corpus
element count remains unmeasured (OB caveat stands); nothing here
re-ranks the saved 250 yet.

## Next round OD proposal

B-continue: apply the new ranks to the saved 250 findings per board
(the corpus-reproduction path already reconstructs them), list every
cluster where `findings_rank` and `distinct_geometry_rank` diverge,
and disposition the top multi-hub clusters by distinct-geometry rank
against saved evidence. This is the OB proposal's second half, now
mechanically supported; F (video material), G (review-fix merge),
and H (free mining) stay queued after, since the misleading
duplicate-inflated baseline is only closed once the saved clusters
are actually read in distinct-geometry order.
