# HARD8: ARC geometry, disposition evidence, and raw-versus-dispositioned HARD census

- Analysis date: 2026-12-17
- Baseline: `HARD7_ANALYSIS.md` at `0d5638e`; the ARC loader and disposition
  annotations are the only production changes in this report.
- Corpus: the seven `.epru` boards in `../corpus-files` (vendored; metadata
  SHA-256 in `corpus/manifest.csv`).
- Shipped reports: `reports/hard8_analysis.json` and
  `reports/hard8_findings.csv`.

## 1. Bottom line

1. The `ARC`/`CARC` path loader no longer stops at the first curve.  The
   arc is treated as a signed sweep (`counter-clockwise positive`) and is
   sampled into a polyline, leaving the exact recorded endpoint in place.
   The skystar AGND pour `e1995` is now loaded as an ordinary
   `Polygon` instead of a two-point stub (53 vertices; the closing edge is
   implicit, so no duplicated closing vertex is stored).
2. The new disposition layer is deliberately evidence-only.  It annotates
   findings with copper-island membership, POUR-outline containment state,
   disposition predicates, and an evidence tag.  It does not add a new
   HARD-to-WARN rule.  A finding is not promoted to WARN merely because both
   sides are in one connected copper island, merely because its island carries
   more than one declared net, or merely because a POUR's containment margin
   is `None`.
3. The only HARD-to-WARN transition remains the pre-existing full-enclosure
   POUR keepout test (`pour_clearance_assumed`).  Raw and dispositioned HARD
   counts are therefore equal on every board; this is reported explicitly
   rather than hidden.
4. The ARC-enabled raw HARD total is **2,775**, not 2,767.  The increase is
   **+8 on skystar**; the other six boards are unchanged.  The HARD7 census
   was made with the old "stop at first ARC" parser.  The exact gain is not
   entirely attributable to `e1995` alone: the same loader fix also admits
   ten previously truncated FILL polygons on skystar.  `e1995` itself
   directly participates in three findings (two `FOREIGN_NET_SHORT` and one
   `SPACING_VIOLATION`), all still HARD.
5. T4's seeded foreign-net short remains a real HARD finding.  The five
   injected foreign-short cases are detected 5/5, and the full injection suite
   is 25/25.  No injected short is hidden by a multi-label-island tag or a
   POUR-outline tag.

## 2. ARC loader fix

The native path format stores an arc as

```
startX startY ARC angle endX endY
```

and `CARC` uses the same branch with negative sweeps.  Before HARD8,
`_parse_polyline()` collected the initial straight segment and then broke at
`ARC`, so any polygon whose path contained a curve could have fewer than
three points and was rejected as a whole.  This was silently correct for
fixtures without arcs but wrong for real boards.

The loader now:

- recovers the radius from the chord and sweep;
- picks the circle centre on the correct side of the chord (the sign of the
  sweep);
- samples the sweep at at most 5 degree steps;
- appends the recorded endpoint exactly so the final polyline vertex is the
  source coordinate, not a floating-point approximation.

`C` continues to be unsupported.  It still stops the outline at its current
point; it is not silently converted into a straight line.  The production
loader therefore distinguishes sampled `ARC`/`CARC` from unsupported curves,
as documented in the module header.

Measured skystar effect: the `AGND` POUR `e1995` (layer 2, four `ARC`
segments) is now present with 53 sampled points.  The same parser change also
admits ten FILL polygons that previously stopped at their first arc.  The
skystar board has 306 PADs and 1,800 LINEs in both versions; its 4 POURs and
22 FILLs currently participate, versus 3 POURs and 12 FILLs before the fix.
The observed HARD count is 123 in the HARD7 snapshot and **131** now.  This
delta is correctly described as "the ARC fix exposes more real geometry",
not as an isolated count of `e1995` contacts.

## 3. Disposition layer

### 3.1 Copper islands

`CopperIslandIndex` is a union-find over elements that touch within a shared
physical copper layer.  It uses the same Euclidean distance primitive as the
scan and `_TOUCH_EPS = 1e-6`.  A `VIA` is one all-layer element and can stitch
layers, exactly as in the finding geometry.  The index records only:

- the physical island root;
- the number of distinct declared net strings on that island;
- the island's element count.

It does not call an island a net, does not merge labels, and does not remove a
finding.  `co_island` in a finding detail therefore means that both endpoints
belong to the same connected copper object; it says nothing about whether the
two declared nets are electrically one net.

For each finding, the resolver re-founds the two elements from the finding's
kind, primitive id, net, and rounded anchor center.  Cases where the element
cannot be resolved are marked `co_island = false` with null island metrics; a
resolution failure is not silently treated as "not co-island" in a positive
sense.

### 3.2 POUR outline state

`pour_outline_unresolved` is set only for a zero-distance POUR/PAD, POUR/VIA,
or POUR/LINE contact where the existing `_pour_containment_margin()` returns
`None`.  That `None` means the foreign envelope is not wholly inside the
POUR polygon (its boundary crosses the pour outline, lies outside, or touches
it).  It is a geometric containment result; it is not an anti-pad clearance
and not a signed gap.  A POUR spacing finding (positive clearance) does not
set the flag, because no containment margin was meaningful there.  A
POUR/POUR or POUR/FILL contact is not translated into a PAD/VIA/LINE
anti-pad test.

The pre-existing keepout rule remains:

- fully enclosed foreign PAD/VIA/LINE;
- margin, after line half-width where applicable, at least
  `pour_clearance`;
- only then WARN plus the `pour-clearance-assumed` tag.

That rule is the only path that changes `HARD` to `WARN` on this branch.

### 3.3 Predicates and stable vocabulary

Each finding receives:

- `co_island`, `island_n_labels`, `island_size`;
- `multi_label_island`;
- `pour_outline_unresolved`;
- `evidence_tags` (a list of evidence classes; additive, not a severity);
- `disposition` and `disposition_tag` (stable review class);
- `disposition_rule` (named rule);
- `disposition_predicate` (the exact measured fields consumed by the rule);
- `disposition_changed` and `level_after`.

The vocabularies are:

- `foreign_net_hard` — geometric contact or spacing, no disposition tag;
- `multi_label_island_review` — co-island with at least two distinct declared
  net strings;
- `pour_outline_unresolved_review` — a PAD/VIA/LINE contact whose POUR
  containment is unresolved;
- `multi_label_island__pour_outline_review` — both pieces of evidence;
- `pour_clearance_assumed_warn` — the pre-existing keepout WARN.

The separate `tag` field is intentionally left exactly as it was.  It is
used by the existing keepout rule; putting a multi-label / outline tag there
would conflate an evidence class with a warning decision and would break
callers that already use `tag` to distinguish the existing POUR assumption.

`scan_elements()` attaches the annotations by default.  `attach_dispositions
=False` returns the geometry-level findings unchanged, and `check_spacing()`
uses the same switch.  This keeps read-only measurements available without
removing the annotations from ordinary callers.

## 4. Raw versus dispositioned HARD

`raw_hard` below is the HARD count from `scan_elements(..., attach_dispositions=False)`;
`dispositioned_hard` is the count after `annotate_dispositions()` has run.
The table also shows the HARD findings carrying the two evidence tags.  The
"both" column is the intersection; on these boards every unresolved POUR-
contact finding is also in a multi-label island.

| board | elements | HARD7 HARD | raw HARD | multi-label-island HARD | POUR-outline-unresolved HARD | both | keepout WARN | dispositioned HARD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `cooleasy-pico2` | 1,207 | 182 | 182 | 139 | 67 | 67 | 239 | **182** |
| `esp32-s3` | 2,325 | 483 | 483 | 449 | 101 | 101 | 918 | **483** |
| `gd32e230` | 1,062 | 404 | 404 | 364 | 52 | 52 | 384 | **404** |
| `liangshanpai-skystar` | 2,818 | 123 | 131 | 119 | 37 | 37 | 662 | **131** |
| `liangshanpai` | 3,093 | 191 | 191 | 178 | 72 | 72 | 778 | **191** |
| `logicpi-fpga-g1` | 11,285 | 1,315 | 1,315 | 1,274 | 148 | 148 | 3,909 | **1,315** |
| `stm32f103c8t6` | 667 | 69 | 69 | 63 | 21 | 21 | 114 | **69** |
| **total** | **22,457** | **2,767** | **2,775** | **2,586** | **498** | **498** | **7,004** | **2,775** |

Raw and dispositioned HARD agree exactly.  The 7,004 WARN findings are the
existing full-enclosure keepout population (all seven boards), not a new
relaxation.  The raw HARD difference of +8 relative to the HARD7 total of
2,767 is the ARC geometry effect described in section 2; it is not a
disposition downgrade.

The seven-board figures were regenerated on 2026-12-17 as a rescan, not only
copied from the earlier HARD7 run.  Each board was processed in its own
subprocess capped at 600 seconds; the observed wall times were 1.75 s
(`stm32f103c8t6`), 4.00 s (`cooleasy-pico2`), 4.19 s (`gd32e230`),
10.51 s (`esp32-s3`), 11.70 s (`liangshanpai-skystar`), 12.46 s
(`liangshanpai`), and 33.71 s (`logicpi-fpga-g1`).  A single repeat run of
`tools/hard8_analysis.py` took 57.9 s in total and reproduced every
per-board raw/dispositioned pair above.  No board was near the timeout, so
the cap did not truncate any measurement.  `raw_hard` comes from
`scan_elements(..., attach_dispositions=False)`; the dispositioned column is
the same finding set after `annotate_dispositions()`.

For contrast, HARD7's original 2,767-HARD census had 2,577 co-island HARD
findings (93.1%).  With the ARC-enabled geometry this report's HARD census
has 2,586 co-island HARD findings; the percentage remains in the same band.
The huge LogicPI component (10,910 elements / 239 labels) is unchanged in
substance; the presence of an island label count is not used as a clearing
test anywhere.

## 5. Negative controls and mutation checks

1. **T4 seeded foreign short.** `inject.inject_all()` was run against the
   read-only fixtures.  All five `FOREIGN_NET_SHORT` injections remain HARD;
   each injection keeps its source net and relocates a segment onto a
   different-net target.  A direct rerun of the five cases produced 4, 2, 3,
   2, and 2 net-pair-matched HARD findings for `foreign_short-01` through
   `foreign_short-05`; every one was HARD, none carried
   `pour-clearance-assumed`, and the multi-label tag was present as
   descriptive evidence only.  The full T4 run detects 5/5 per class (25/25
   overall).  No injected short is hidden by a multi-label-island tag or a
   POUR-outline tag.
2. **Multi-label mutation.** A second and third pad were added in a synthetic
   island and relabelled; the island's label count was recomputed from the
   current element labels (`2 -> 3`) without changing the HARD level.  Relabelling
   a member can change the evidence count; it cannot clear the contact.
3. **Keepout-boundary mutation.** A line whose copper envelope leaves exactly
   6.0 mil of room is WARN; changing one endpoint to 7.999 leaves the margin
   one thousandth below the gate and remains HARD.  The boundary is reported
   without rounding to zero or silently clipped.
4. **Outline mutation.** A line starting fully outside and ending inside a
   POUR (`containment_margin is None`) remains HARD and receives the
   `pour_outline_unresolved` evidence tag.  The same line inside a completely
   enclosing POUR with insufficient margin also remains HARD. A spacing case
   with positive clearance is not mislabeled as an outline failure.
5. **Annotation preservation.** Calling `annotate_dispositions()` on an
   already annotated result leaves `level`, and `attach_dispositions=False`
   leaves the detail dictionary free of the disposition keys before the
   authoritative annotation is applied.

Test evidence: the repository's pytest-compatible test functions run the
full suite in this checkout with **118 passing tests and 0 failures**.  The
pre-existing golden baseline is unchanged: the Demo PCB still has 12
elements (`LINE 7`, `VIA 1`, `PAD 4`) and no findings; the six-layer fixture
still produces its 64 cross-net POUR overlaps, all WARN under the existing
keepout rule.  The committed HTML samples were regenerated solely to repair a
stale board-outline serialization; their finding/level content is unchanged.

## 6. Reproduction

```sh
PYTHONPATH=src python3 tools/hard8_analysis.py
PYTHONPATH=src python3 tests/test_arc_polyline.py
PYTHONPATH=src python3 tests/test_disposition.py
PYTHONPATH=src python3 tools/run_t4.py
```

`tools/hard8_analysis.py` writes the per-board JSON/CSV artifacts used by
this report.  It never edits production code; its raw pass explicitly uses
`attach_dispositions=False`, and its dispositioned pass invokes
`annotate_dispositions()` against the copper-island index.

## 7. Limits

- The ARC reconstruction is a sampled polyline.  It preserves the endpoints
  and the sweep direction, but a 5-degree chord is a geometric approximation;
  the result is not claimed to be a CAD-equivalent Bézier/arc evaluation.
- `POUR` records are not a netlist.  Co-island membership is not a same-net proof, and
  a multi-label island can contain both a genuine short and unrelated copper.
- A `None` containment margin is an envelope boundary result, not a signed
  metal-to-metal gap.  It is not converted into a negative clearance.
- The disposition layer does not infer anti-pads, keepouts, aliases, or
  fabrication data.  `keepIsland` and `fineness` are not cutout symbols and
  are not used here.
- The T4 suite is a deterministic synthetic test, not an electrical audit of
  the seven production boards.
