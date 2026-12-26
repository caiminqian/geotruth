# Round NX — foreign-net <4 mil cluster ledger (queue B)

Baseline `c19fb87`; code commit `550ecbe`. Coordinator hand-finish after the
dispatched opencode run died silently with no edits (MY–NW precedent).

## Characterization (re-measured, not trusted blindly)

`reports/foreign-lt4-20261220.json` re-read and recomputed: selected 250,
totals boards=15 elements=51776 findings=41292 foreign_net_hard=2377, bands
{foreign_total 2377, foreign_short 0, lt_4_mil 250, 4_to_6_mil 2127,
over_6_mil 0}, clearance range 0.001–3.993 mil, all HARD/foreign_net_hard.
Top boards: candis-esp32s31-6L 42, cooleasy-pico2 31, bk7258-4L 27,
huangshanpai-sf32-4L 27, lushanpai-k230-6L 24. Sorted kind pairs: LINE-PAD
98, PAD-PAD 38, PAD-POUR 28, PAD-VIA 25, LINE-POUR 25, POUR-VIA 19 (the
dispatch note's "VIA-POUR 18" was unsorted/undercounted), LINE-VIA 7,
FILL-PAD 5, LINE-LINE 3, POUR-POUR 2. Distinct geometry pairs recomputed
224. The 250 are not regenerable in-repo (corpus boards live outside it;
only the saved report + `tools/foreign_lt4_ledger.py` are in-tree), so
clustering is pinned on the saved subset plus synthetic fixtures.

## Change

`foreign_lt4_cluster_ledger(findings)` in `src/geotruth/check3.py`, beside
`summarize_spacing_bands`. Selection is exactly the `lt_4_mil` band
(foreign_net_hard, touch-eps < clearance < 4.0; shorts excluded). Cluster
key: connected components over shared element identity
(kind, primitive_id, net, center) on either side — a hub element fanning
out to many partners is one row. Rows carry findings, distinct_elements,
kind_pairs (sorted), nets (sorted), clearance_min/max; ranked by findings
desc, then clearance_min, kind_pairs, nets, smallest element key
(deterministic, input-order independent). Applied per board to the saved
250 it reproduces cluster_summary exactly: 125 clusters, 56 multi-finding,
69 isolated, 181 findings in multi clusters, 355 distinct elements, top
cluster 18 findings. `disclose_foreign_lt4_clusters` adds the
`foreign_lt4_clusters` key to cli `check3` and report_html results only
when nonzero; no finding/level/verdict change.

Zero-case byte identity (cli check3 on tests/fixtures/pcb_wired/PCB2.epcb2,
json.dumps sort_keys, sha256 before = after): default lt_4_mil=0
`18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f` (369 B);
--min-spacing 10 over_6_mil=1
`ec01b39fe03304e50184e47c37e82608ecaecd650a58f47c3f88d9ff03a33ed3` (1669 B).

## Tests (exact)

- `python3 tests/test_check3.py`: 24 passed (21 baseline + 3 new: hub
  grouping/exclusions/order-independence, zero-case untouched, saved-corpus
  reproduction).
- `python3 tests/test_check4.py`: 23 passed, unmodified.
- `tests/test_check4_coverage_audit.py` test_* invoked directly: 72 passed.
- `python3 tests/test_report_html.py`: exit 0 (19 test functions).

## Caveats

Ledger is per-invocation (single board via cli); cross-board aggregation
stays with the corpus tool. Element identity trusts primitive_id+center as
emitted; duplicate geometry pairs (224 distinct of 250) are counted as
separate findings inside their cluster, not deduped.

## Next round NY proposal

B-continue: add per-cluster hub verdict (single-hub fanout vs mesh vs
isolated, as in the saved clusters' `verdict`) plus distinct-geometry count
per row — the ledger now ranks clusters but cannot yet say whether a big
row is one hub element or many independent pairs, which is the triage
question the 250 raise.
