# Round NZ — duplicate-geometry resolution in <4 mil cluster ledger (queue B)

Baseline `a8d0ba1`; code commit `686b4a4`. Coordinator hand-finish after the
dispatched opencode run died silently ~1 min in with no edits; its partial
characterization was re-measured, not trusted.

## Characterization (saved 250, re-measured)

The 11 `DUPLICATE_GEOMETRY` clusters hold 42 findings / 16 geometries /
26 excess, in two pure classes, no mixed cluster, no mirrored a/b order:

- Duplicate-source (same ordered primitive-id pair repeated, all saved
  fields identical): 4 gd32e230 clusters, 20 findings / 5 geometries /
  15 excess — C003 8->2 (two geometries x4), C008/C009/C010 4->1 each.
- Coincident-id (one side same id, other side a distinct id at identical
  kind/net/center/layer): 7 bk7258-4L clusters, 22 findings /
  11 geometries / 11 excess — C004/C005 6->3 each, C023/C025/C026/C027/
  C028 2->1 each.
- Mirrored: 0. Globally per board the same 16 geometry groups are the
  only duplicates; none spans clusters or sits in a non-duplicate cluster.
  Within every group level, finding kind, disposition, and unordered net
  pair are constant (all HARD `SPACING_VIOLATION`).

## Dedup safety verdict: not safe at scan level, disclosure only

Collapsing on NY geometry identity would shrink 250->224 and preserve
net pair / clearance / kind pair of the retained finding, but: the key
excludes level, finding kind, and primitive size/shape (synthetic pair
with same key, WARN vs HARD, collapses to one — representative choice
could drop the HARD); coincident ids are distinct primitives (collapse
drops distinct elements 355->347); and all 11 rows change findings
count/ranking and `hub_verdict` (125 clusters become 77 isolated /
40 single-hub / 8 multi-hub). Even the exact-duplicate subset changes
every count downstream, and its root cause (why one primitive pair is
emitted 4x) is upstream of findings. No finding is removed.

## Change

`foreign_lt4_cluster_ledger` rows with excess now carry
`duplicate_excess` (= findings - distinct_geometry, saved field name)
and `duplicate_sources`, the excess split into `duplicate_source` /
`coincident_id` / `mirrored` against each geometry group's majority
ordered variant (input-order independent; mirrored outranks coincident).
Both keys absent when excess is zero, so non-duplicate rows and the
zero case are unchanged: cli `check3` on
`tests/fixtures/pcb_wired/PCB2.epcb2`, `json.dumps(sort_keys=True)`,
before = after = 369 B, sha256
`18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`.
No finding, level, verdict, or ranking change.

## Tests (exact)

- `python3 tests/test_check3.py`: 26 passed (25 baseline; +1 synthetic
  duplicate-source/coincident/mirrored/mixed/no-collapse test; saved-
  corpus test now also pins duplicate_excess multiset vs saved clusters,
  total 26, source split 15/11, keys absent at zero excess).
- `python3 tests/test_check4.py`: 23 passed, unmodified.
- `tests/test_check4_coverage_audit.py` `test_*` invoked directly: 72 passed.

## Caveats

Source classification trusts emitted primitive ids exactly; a missing
id pair would read as `duplicate_source`. Geometry identity still trusts
center/layer/clearance exactly — near-duplicates count as distinct.
Saved-corpus boards are not re-runnable in-repo; classification is over
the saved subset, as in NY.

## Next round OA proposal

B-continue, duplicate-source root cause: trace why gd32e230 emits one
primitive pair 4x (element duplication at load/footprint expansion?)
with a synthetic fixture reproducing duplicate elements, and evaluate
element-level exact-identity dedup (kind/id/net/geometry/layers/size) —
the only route that could shrink the 250 without the finding-level
losses above. Higher value than F (video assets), G (review merge),
H (free mining): it targets the 15 excess that are provably exact
duplicates, now isolated per row by `duplicate_sources`.
