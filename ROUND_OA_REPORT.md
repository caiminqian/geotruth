# Round OA — duplicate-source root cause + element-level exact dedup (queue B)

Baseline `7fa12bb`; code commit `054a3bb`. Coordinator hand-finish after the
dispatched opencode run died silently with no edits. No push; pre-existing
modified reports and untracked logs untouched.

## Root-cause characterization

Duplicate elements enter only through `_load_elements` appends, one element
per source row/link, with no identity check: LINE/VIA/POLY/POUR/FILL records
append directly, and each `PAD_NET` link expands one PAD element.
COMPONENT/FOOTPRINT-PAD definitions are dict-keyed by id (later row
overwrites), so footprint expansion itself does not multiply pads — repeated
`PAD_NET` links do. `extract.py` shares none of this path. Since Round MY,
`scan_elements` already dedups finding emission by geometric pair identity
(ignoring `primitive_id`), so live findings no longer duplicate (saved lt4
250 -> live 224); what still counted rows, not primitives, was the element
list itself: cli `elements`/`element_counts` and copper-island
`island_size`. Synthetic pre-OA probe: LINE row x4 + coincident distinct-id
row + partner = 6 elements, 1 HARD finding; touching pair with one side x4
gave `island_size` 5 for 2 physical primitives.

## Dedup safety verdict: safe with full-geometry exact key, implemented

The literal center/layer/size key is not sufficient (a segment rotated about
its center shares all three), so the implemented key is stricter:
non-empty `primitive_id` + kind + net + layer + covered layers + full
unrounded geometry (segment endpoints order-free + width; circle center +
radius + hole radius; polygon points canonical over rotation/reversal).
Exact copies share every input to clearance/kind/level/net-pair and island
label sets, and first-occurrence retention keeps the same representative
element MY emission would keep, so no finding can change; only row-count
evidence (`elements`, `island_size`) corrects to physical primitives.
Coincident distinct-id primitives keep distinct keys and are retained;
unnamed elements (empty id proves no identity) and same-id elements with
different geometry/net/width/hole are retained. `_load_elements` now returns
`_dedup_exact_elements(elements)`; `scan_elements` direct callers keep MY
emission dedup unchanged.

Synthetic proof (new tests): exact LINE rows x4 + coincident `a2` + partner
load as `[a, a2, b]` (6 rows -> 3) with the single HARD
`SPACING_VIOLATION`, clearance 3.0, net pair A/B unchanged; touching pair x4
keeps one HARD short with `island_size` 2 (was 5); POUR rows x4 + enclosed
LINE load as 2 elements, one WARN `pour-clearance-assumed` preserved;
`PAD_NET` link x3 expands pad `p0` once while coincident pad `p1` is
retained; key guards pin rotated-segment/width/net/hole/unnamed retention
and reversed-endpoint collapse.

Zero case byte-identical: cli `check3` on
`tests/fixtures/pcb_wired/PCB2.epcb2`, `json.dumps(sort_keys=True)`,
before = after = 369 B, sha256
`18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
(12 elements, 0 findings; fixture has no exact duplicates).

## Tests (exact)

- `python3 tests/test_check3_dedup.py`: 10 passed (5 baseline + 5 OA).
- `python3 tests/test_check3.py`: 26 passed.
- `python3 tests/test_check4.py`: 23 passed, unmodified.
- `tests/test_check4_coverage_audit.py` `test_*` invoked directly: 72 passed.
- Related: disposition 16, pour-semantics 6, pad-geometry 3, sixlayer rc=0.

## Caveats

PAD `primitive_id` is footprint-scoped, so two distinct components with
coincident pads sharing local id/net/geometry are indistinguishable in the
element representation and collapse as exact duplicates; findings/island
labels are unaffected either way (identical geometry), only `island_size`
could undercount that indistinguishable case by the excess. Saved-corpus
boards are not re-runnable in-repo, so gd32e230 element-count reduction
(expected ~4x on duplicated records) is not re-measured here; the NZ ledger
disclosure over the saved 250 is unchanged. Near-duplicates (any float
difference) are distinct by design.

## Next round OB proposal

B-continue closeout: sync stale duplicate-era numbers in docs/ledger text
(MY owed 24,100/2,377/250/2,127 -> 23,349/2,333/224/2,109; NZ/OA now also
change element-count citations) and audit coincident-id island/resolution
semantics synthetically, closing the duplicate axis. Higher value than F
(video assets), G (review merge), H (free mining): stale counts actively
mislead every later round's baseline, and this is the last open item on the
axis OA/NZ isolated; F/G/H remain queued after.
