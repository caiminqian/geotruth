# Round NY — hub verdict + distinct geometry in <4 mil cluster ledger (queue B)

Baseline `d8a55c9`; code commit `a69b80d`. Coordinator hand-finish after the
dispatched opencode run died silently ~1 min in with no edits (MY–NX
precedent); its partial characterization was re-measured, not trusted.

## Characterization (saved 250, re-measured)

`reports/foreign-lt4-20261220.json` clusters split exactly as the partial
note claimed: 125 clusters = 69 `ISOLATED_PAIR` (69 findings) + 56 multi:
38 `SINGLE_HUB_FANOUT` (112 findings; the one hub covers all findings in
38/38), 11 `DUPLICATE_GEOMETRY` (42 findings collapsing to 16 distinct
geometries; all 26 duplicate-excess findings live here; hub counts 1–5,
top-hub coverage 0.5–1.0), 7 `MULTI_HUB_CLUSTER` (27 findings; 2–4 hubs,
top-hub coverage 0.5–0.75; e.g. C006 5 findings/5 geometries, two PAD
hubs ×3; C014 4/4, VIA×3 + POUR×2). Distinct geometry totals 224/250 and
equals findings in every non-duplicate cluster.

## Change

Each `foreign_lt4_cluster_ledger` row in `src/geotruth/check3.py` gains
`distinct_geometry` and `hub_verdict`, aligning names with the saved
clusters' `verdict`/`unique_geom_pairs` rather than inventing new ones.
Geometry identity ignores `primitive_id`: sorted per-side
`(kind, net, center, layer, clearance)`, as in
`tools/foreign_lt4_ledger.py` (board omitted; ledger is per-invocation).
Verdict precedence, deterministic: 1 finding → `ISOLATED_PAIR`; else
`distinct_geometry < findings` → `DUPLICATE_GEOMETRY` (duplicate emission
outranks hub shape, as saved); else exactly one element on ≥2 finding
sides → `SINGLE_HUB_FANOUT`; else `MULTI_HUB_CLUSTER`. Disclosure still
only when nonzero; no finding/level/verdict or ranking change.

Zero-case byte identity (cli `check3` on
`tests/fixtures/pcb_wired/PCB2.epcb2`, `json.dumps(sort_keys=True)`,
before = after, baseline via `git archive`): default
`18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
(369 B); `--min-spacing 10` also identical before/after (1727 B,
`6d676915…`; NX's 1669 B figure used a different invocation).

## Tests (exact)

- `python3 tests/test_check3.py`: 25 passed (24 baseline, hub/isolated
  expectations extended, +1 new duplicate-outranks-single-hub /
  multi-hub chain test; saved-corpus test now also pins the
  69/38/11/7 verdict split, distinct-geometry sum 224, and the full
  (findings, distinct_geometry, hub_verdict) multiset vs saved clusters).
- `python3 tests/test_check4.py`: 23 passed, unmodified.
- `tests/test_check4_coverage_audit.py` `test_*` invoked directly: 72 passed.
- `python3 tests/test_report_html.py`: exit 0.

## Caveats

Hub counting is per finding side (saved-ledger semantics), so a
self-pairing element would count twice; no such case in the saved 250.
Geometry identity trusts emitted center/layer/clearance exactly; near-
duplicate geometry differing in any field counts as distinct.

## Next round NZ proposal

B-continue, duplicate-geometry resolution: the 11 `DUPLICATE_GEOMETRY`
clusters hold 42 findings for 16 geometries — the only class where
finding count overstates geometry, now identifiable per row. Characterize
same-primitive-id vs coincident-id sources per cluster (saved
`verdict_detail` splits them) and test on synthetic fixtures whether
scan-level dedup is safe, without changing any HARD verdict until proven.
Higher value than F/G/H: it is the last queue-B item that can shrink the
250 itself rather than redescribe it.
