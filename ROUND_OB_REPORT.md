# Round OB — duplicate-axis closeout: stale numbers + coincident-id audit (queue B)

Baseline `80fae71`; code/docs commit `885dbe3`. Coordinator hand-finish
after the dispatched opencode run died silently ~1 min in with no edits.
No push; pre-existing modified reports and untracked logs untouched.

## Number sync: MY counts already live, element count was the stale one

Grep of docs/src/tools for 24,100 / 2,377 / 250 / 2,127 found the MY
sync already done: README, `docs/ACCEPTANCE.md`, `docs/ADJUDICATION.md`,
`docs/FOREIGN_LT4_LEDGER.md`, `docs/VIDEO_SCRIPT.md` and
`docs/VIDEO_SHOTLIST.md` already cite live 23,349 / 2,333 / 224 / 2,109,
with the old numbers only as explicitly labelled pre-dedup/saved
snapshots (kept). No live-behaviour citation of the old finding counts
remained, so none was rewritten.

What was still stale was the element count: 51,776 is the Round MY
census, counted before OA element-level exact dedup, yet README,
ACCEPTANCE T2/T3, ADJUDICATION, the lt4 ledger census and the video
shotlist cited it as the current corpus size. Live element count is
now lower by the exact-duplicate excess, but the corpus is not in-repo
and was not re-measured, so no replacement number was invented: each
citation now labels 51,776 as the Round MY / pre-OA census, not a live
count. Finding counts (40,225 / 23,349 / 2,333 / 224 / 2,109) are
unaffected by OA and unchanged.

Also closed: `tools/foreign_lt4_ledger.py` is the historical generator
of the saved pre-dedup 250 ledger — its headings hardcode 250 while
live selection is 224 and live elements dropped under OA, and a rerun
overwrites the saved ledger/JSON. Its docstring now says do not rerun
it to regenerate that evidence, and the shotlist verification step no
longer instructs rerunning it.

## Coincident-id audit verdict: consistent, no fix, semantics pinned

Distinct-id coincident primitives retained by OA are treated as
distinct elements in both resolutions, each within its domain:

- Copper island (element domain): `CopperIslandIndex` unions per
  element index and `size` counts every retained element;
  `_element_index` keys resolution by `(kind, primitive_id, net)`, so
  coincident ids resolve separately. Synthetic touching a1/a2 (same
  net/geometry) + foreign b: one `FOREIGN_NET_SHORT`, `island_size`
  3 (not 2 geometric positions), `island_n_labels` 2.
- `<4 mil` ledger (finding domain): `_lt4_element_key` includes
  `primitive_id`, so saved-style findings differing only by coincident
  id count 3 distinct elements / 1 distinct geometry, disclosed as
  `duplicate_excess` 1, `duplicate_sources {"coincident_id": 1}`.
  Live, MY emission dedup emits the geometric pair once, so the
  findings-only ledger row is 1 finding / 2 distinct elements / 1
  geometry, `ISOLATED_PAIR`, no excess keys — the suppressed
  coincident id is a retained element (counted by `island_size`)
  that never appears as a finding side. That asymmetry is by
  construction, not a miscount in either resolution.

Pinned by new `test_coincident_id_island_and_lt4_ledger_resolution`
in `tests/test_check3_dedup.py`. No production code changed.

Zero case byte-identical: cli `check3` on
`tests/fixtures/pcb_wired/PCB2.epcb2`, `json.dumps(sort_keys=True)`,
369 B, sha256
`18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`.

## Tests (exact)

- `python3 tests/test_check3_dedup.py`: 11 passed (10 baseline + 1 OB pin).
- `python3 tests/test_check3.py`: 26 passed.
- `python3 tests/test_check4.py`: 23 passed, unmodified.
- `tests/test_check4_coverage_audit.py` `test_*` invoked directly: 72 passed.

## Caveats

Live post-OA corpus element count remains unmeasured (corpus not
in-repo); 51,776 must not be quoted as live until a corpus rerun.
The lt4 ledger generator remains a historical artifact with hardcoded
250 headings — labelled, not refactored. OA caveats stand (footprint-
scoped PAD id collapse, near-duplicates distinct by design).

## Next round OC proposal

B-continue, per-cluster HARD resolution on the deduped set: re-rank
the saved lt4 clusters by distinct geometry (224; NZ measured the
collapsed shape as 77 isolated / 40 single-hub / 8 multi-hub) and
disposition the top multi-hub clusters against saved evidence,
instead of the pre-dedup 250 ranking every later round still reads.
Higher value than F (video material), G (review-fix merge) and H
(free mining): the duplicate axis is now closed, and the remaining
misleading baseline is cluster ranking computed on duplicate-inflated
counts; F/G/H stay queued after.
