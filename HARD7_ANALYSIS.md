# HARD7 analysis: multi-label copper islands and POUR boundary semantics

- Analysis date: 2026-12-17
- Baseline: HARD6 at `3b52c72`; HARD6 remains the published baseline.
- Read-only: no production geometry, threshold, or finding level was changed.
- Corpus: seven `.epru` boards in `../corpus-files` (vendored; metadata SHA
  in `corpus/manifest.csv`).

## 1. Question and bottom line

HARD6 closed the two largest structural hypotheses, layer mixing and broad
label-allocation failure. HARD7 tests the remaining two questions:
(a) HARD findings inside multi-label copper islands are not automatically
contradictory; (b) a `POUR`/`POURED` mode is not a "clearance" or
`antipad` measurement. The second requires a boundary between conclusions
available from declared geometry and conclusions that require final
fabrication data.

The results:

1. **2,577 of 2,767 HARD findings (93.1%) lie inside a connected copper
   island that also carries at least one separately declared net.** This is
   not a same-net proof. Connected copper is exactly the medium in which a
   genuine short and an ordinary multi-net island both exist.
2. The co-island population is not homogeneous. It ranges from 2-element
   islands (a line plus a pad) to a 10,910-element component carrying 239
   distinct declared nets. A large component proves reuse of copper by
   several nets, not that any particular contact is spurious.
3. **POUR is an intention record.** The corpus holds 60 POUR and 60 POURED
   records (one board repeats two POUR ids), but POUR carries no anti-pad
   or clearance field, and POURED exposes only local `pourFill` contours with
   no placement/transform. No cutout can be read out of either record. Worse,
   the `pourFill` frames are not board-scale; using them as final-air geometry
   introduces an unknown affine offset.
4. A POUR-involving HARD finding cannot be converted to a "manufacturing
   artifact" on the strength of the POUR alone. A mid-plane overlap needs a
   second geometry source (or a real anti-pad model) before it can be
   decided.

The disposition recommendation is conservative: **keep the 2,767 HARD labels**.
HARD7 adds annotations (island membership, POUR envelope class, evidence
class) and routes mixed/floating cases to review. It does not clear findings
because of `co_island`, `keepIsland`, or merely because no anti-pad field
exists.

## 2. Method and scope

- Inputs: `check3.load_elements(path)` then `check3.scan_elements(elements)`
  with unchanged defaults `min_spacing=6.0` mil and `pour_clearance=6.0` mil.
  Only `finding.level == "HARD"` are counted; `WARN` records are untouched.
- Island reconstruction: union-find over elements whose layer sets intersect,
  with contact defined by `check3._distance() <= EPS` (`EPS=1e-6`). This is
  geometrically equivalent connectivity, not an electrical net; it is used
  only as an island descriptor.
- PAD nets: PAD records carry no usable direct net in these files. The
  authoritative reference is the `PAD_NET` record
  `["PAD_NET", component, padNumber, padId]` with body `{"padNet": ...}`.
  Links are re-resolved by absolute pad centre computed from `COMPONENT`
  placement plus footprint-local PAD centre; HARD6 gives the full identity
  test.
- POUR audit: all POUR and POURED records are enumerated; their body keys and
  result-layer content are inspected, not interpreted as board-space keys.
- Samples: selected from the full census in `reports/hard7_findings.csv`, not
  by ad hoc point picking. Island metadata is `reports/hard7_islands.csv`;
  rendered summaries are `reports/hard7_analysis.json`; the 20 traced examples
  are `reports/hard7_sample_trace.json`.

The measurement is one layer snapshot per board. It is not a fabrication-aware
DRC pass and does not recover hidden anti-pads. Section 11 lists the
consequences.

## 3. Island census

| quantity | value |
|---|---:|
| reconstructed copper islands | 2,535 |
| single-label islands | 2,483 |
| multi-label islands | 52 |
| largest island (elements) | 10,910 (`logicpi-fpga-g1`) |
| largest distinct-label count in one island | 239 (`logicpi-fpga-g1`) |
| islands with ≥10 elements | 102 |
| HARD findings co-island | 2,577 |
| HARD findings not co-island | 190 |

The island count is not a net count. An island aggregates every element that
touches an element already in it on an intersecting layer; "island" therefore
includes connectors, terminating pads, and entire coplanar copper. A one-label
island is not asserted to be electrically one net; a multi-label island is not
asserted to be shorted.

Co-island findings are dominated by four very large components. The
label-count histogram over all 2,577 co-island findings is:

| distinct labels on island | co-island HARD findings |
|---:|---:|
| 2 | 112 |
| 3 | 31 |
| 4 | 18 |
| 6 | 22 |
| 7 | 17 |
| 9 | 51 |
| 23 | 45 |
| 25 | 296 |
| 31 | 99 |
| 49 | 68 |
| 72 | 172 |
| 93 | 396 |
| 239 | 1,250 |

The 25-, 72-, 93-, and 239-label buckets contain 2,114 findings (296 + 172 +
396 + 1,250), or 82.0% of 2,577. The concentration is amplified by the fact
that a large island can contribute a contact between almost any two of its
(distinct) labels. This is a structural artifact of any label-blind union, not
a claim that the contacts are faults.

The largest four components are logicpi (10,910 elements / 239 labels),
liangshanpai (1,650 / 72), esp32-s3 (1,631 / 93), and
liangshanpai-skystar (927 / 49).

## 4. Findings outside a co-island

The 190 non-co-island findings are not a suspicious set merely because they are
not embedded in a shared component. Per `reports/hard7_analysis.json` they
split into three groups:

- **134**: one endpoint lies in a multi-label component and the other lies in
  a one-label component (or could not be indexed as a component).
- **44**: each endpoint lies in a multi-label component (the two components
  differ; the count does not distinguish adjacency from a shared boundary).
- **12**: both endpoints are in single-label components, or at least one
  component could not be resolved.

That classification comes from the component-level tags carried in the
census, not from a second union. It is not a quality score. It says only that
the 12 lack the "shared large component" explanation that applies to most of
the 2,577; it does not say the 12 are contamination.

## 5. Per-board census

| board | HARD | islands | multi-label islands | co-island HARD | not co-island |
|---|---:|---:|---:|---:|---:|
| `logicpi-fpga-g1` | 1,315 | 132 | 10 | 1,274 | 41 |
| `esp32-s3` | 483 | 227 | 14 | 449 | 34 |
| `gd32e230` | 404 | 55 | 8 | 364 | 40 |
| `liangshanpai` | 191 | 322 | 3 | 178 | 13 |
| `liangshanpai-skystar` | 123 | 1,259 | 7 | 110 | 13 |
| `cooleasy-pico2` | 182 | 345 | 4 | 139 | 43 |
| `stm32f103c8t6` | 69 | 195 | 6 | 63 | 6 |
| **total** | **2,767** | **2,535** | **52** | **2,577** | **190** |

## 6. POUR / POURED inventory

The seven boards contain 60 `POUR` records and 60 `POURED` records. Per board,
POUR-count / POURED-count: cooleasy-pico2 16/16, esp32-s3 11/11,
gd32e230 4/4 (two POUR identifiers occur twice, once per layer; the four
POURED records resolve to those same two ids), liangshanpai 9/9,
liangshanpai-skystar 4/4, logicpi-fpga-g1 12/12, stm32f103c8t6 4/4. The gd32
pattern is a record-level duplication, not a different geometry; the shape audit
still finds no board-space transform.

Source-level facts:

- POUR top-level keys are consistently
  `groupId, keepIsland, layerId, locked, name, netName, order, partitionId,
  path, pourType, width, zIndex`. There is no `clearance`, `antipad`, `keepout`,
  `thermal`, `spoke`, or `cutout` field.
- POURED's top-level key is only `pourFill`. Each shape has `id`, `path`,
  `strokeWidth`, `fill`, and nothing else. There is no board-space placement
  or transform.
- `keepIsland = false` on every sampled POUR; `fineness` is 8 throughout.
  Neither field names a cutout.
- `POURED` is not board space. In `stm32f103c8t6`, POUR `e3565` has a declared
  envelope of 2,155.3976 x 984.252 mil while its POURED shapes are local paths
  on a ~200 x 90 mil scale. In `logicpi-fpga-g1`, POUR `e3289` (GND) has a
  1,826 x 2,772 mil envelope; its `pourFill` shape `e2229` is a 164 x 262 mil
  local contour. No transform, offset, or placement field accompanies either
  side, so the published contours cannot be put back into board coordinates.
  The comparison is strongest when interpreted as a scale mismatch: the fill
  cannot be a scaled copy of the envelope, and we should not treat either as a
  mask for the other.
- 57 of the 60 POURs are on nets that also occur on non-POUR elements in the same
  island; the remaining 3 are in single-label islands. Both are ordinary; the
  first is not proof of electrical correctness, and the second is not proof of
  anything except that the island is self-consistent.
- PAD bodies in this corpus do carry other per-pad fields: `plated`, `hole`,
  `defaultPad`, `specialPad`, `connectMode` and (where present) `spokeAngle`,
  `spokeSpace`, `spokeWidth`. None of them is a free-form cutout polygon. The only
  boolean-shape field in the POUR family is the `fill` flag inside `pourFill`.
  There is no clearance/anti-pad table, no cutout geometry, and no extractable
  "keepout vs pad" relation.

There is no source field that can be read as "this pad was cut out." Absence
of a cutout field is not absence of a cutout.

## 7. POUR-related HARD population

By direct field inspection, **1,049 of the 2,767 HARD findings involve a
POUR on at least one side**. The containment metric
`check3._pour_containment_margin()` for this subset gives:

| margin situation (any foreign kind) | findings |
|---|---:|
| not fully contained in the POUR envelope (`None`: boundary crossed or element outside) | 791 |
| negative margin (the foreign circle's radius or line half-width reaches the boundary from inside) | 123 |
| small non-negative margin, `0 <= m < 6` mil (zero included) | 129 |
| margin `>= 6` mil | 6 |
| **total** | **1,049** |

The decisive point is not that the downgrade has already removed a visible
band of violations; it is that the downgrade's eligibility test is narrower
than the raw margin. `pour-clearance-assumed` fires only for a foreign PAD,
VIA, or LINE at a zero-distance contact whose enclosure margin is at least
`pour_clearance` (6.0 mil). Every one of the 1,049 findings fails that test:
791 have no full-enclosure margin, 123 have a negative margin, 129 fall
below 6.0 mil, and the six that reach 6.0 mil are four POUR/FILL and two
POUR/POUR pairs, not PAD/VIA/LINE. A 5.905-mil margin therefore remains HARD,
as does a boundary-crossing element (`None`).

Two further points matter for interpretation:

- The margin is a containment test, not a metal-to-metal measurement. A
  negative value denotes an element whose boundary protrudes through the
  envelope; it is not a signed gap.
- The 5.905 sample (pico2, POUR `e3002` versus PAD `e12`) is a matter of
  0.095 mil below the engine's own keep-out. That is a threshold artifact of
  the chosen 6.0 setting and must not be re-described as "definitely inside."

## 8. Stratified sample of 20 findings

### 8.1 Construction

The sample was drawn from the 2,767-row census to test the mechanisms that
could be mistaken for mass-exoneration, not to estimate a population
proportion. It covers all 13 unordered kind pairs that occur in the corpus,
with a deliberate surplus of boundary-adjacent and near-threshold cases.

Distributions in the sample (from `reports/hard7_sample_trace.json`):

- 13 of 20 have `clearance <= 0` under the checker's distance function.
- 6 of 20 have `0 < clearance < 6`; two of those are within 0.04 mil of the
  nominal threshold (#14 at 5.972 and #19 at 5.963).
- One (sample #13) has clearance exactly 6.0; the value is reported, not
  clipped.
- 10 of 20 contain a POUR; 9 of those 10 are envelope intersections at zero
  or negative distance, and the tenth is a spacing case at 5.181 mil.
- 17 of 20 are co-island; 3 are non-co-island (samples #4, #12 and #14).
- One co-island case, sample #10, is a 2-element, 2-label island; it is not
  representative of the 239-label component but tests whether co-island status
  alone can be an exclusion rule.

### 8.2 Traced records

Each row below is a ground-truth trace. PAD nets come from `PAD_NET`, not
from the PAD's empty `netName`; all coordinates are mil.

| # | pair | declared nets | raw geometry and links | reduction |
|---|---|---|---|---|
| 1 | logicpi LINE `e1053` / POUR `e3289` | `PB4/SPI2_MISO` / `GND` | LINE layer 1, width 4.7, (1732.162,2749.138)→(1897.285,2749.138). POUR `e3289`, `name=POUR7`, layer 1, `GND`; one endpoint inside, one outside; boundary crossed | not fully contained |
| 2 | pico2 LINE `e2020` / POUR `e3002` | `USB2_D-` / `GND` | LINE layer 1, width 9.6, (278.505,403.108)→(252.178,403.108); POUR `e3002`, layer 1, `GND`; both endpoints inside; margin offset by line half-width | −1.692 |
| 3 | pico2 LINE `e163` / POUR `e3002` | `USB2_D+` / `GND` | LINE layer 1, width 9.6, (350.280,413.615)→(350.280,405.579); same POUR `e3002`; fully inside but keep-out room below 6.0 | 0.779 |
| 4 | logicpi VIA `e1145` / POUR `e6337` | `$6N80321` / `+5V_IN` | VIA declares net `$6N80321`, hole 12, outer diameter 15.4; POUR `e6337`, layer 18, `+5V_IN`; not fully contained | not fully contained |
| 5 | esp32 VIA `e534` / POUR `e2721` | `3V3` / `AU_GND` | VIA declares `3V3`; POUR `e2721`, layer 16, `AU_GND`; partial overlap of the via disc with the envelope | −7.875 |
| 6 | skystar POUR `e2060` / PAD `ie67` | `GND` / `PE15` | POUR `e2060`, layer 1, `GND`. PAD link `["PAD_NET","e57","21","ie67"]` → `PE15`; absolute centre (−750.0, 6.653); plated elliptical pad `num=21`; pad crosses the envelope | −29.018 |
| 7 | pico2 POUR `e3002` / PAD `e12` | `GND` / `3V3` | POUR `e3002`, `POUR9`, layer 1, `GND`. PAD link `["PAD_NET","e18","2","e12"]` → `3V3`; absolute centre (1000.46,572.5); pad wholly enclosed; residual margin 0.095 mil smaller than the 6.0 downgrade | 5.905 |
| 8 | logicpi POUR `e24726` / PAD `ie51` | `+3.3V` / `EX_IOT9A_F14` | POUR `e24726`, layer 18, `+3.3V`; PAD link `["PAD_NET","e435","5","ie51"]` → `EX_IOT9A_F14`; pad outline not wholly inside the pour envelope, so boundary is crossed | not fully contained |
| 9 | logicpi LINE `e1` / PAD `e33` | `$9N405` / `PA15/SPI2_NSS` | LINE layer 1, width 4, (1698.778,3091.755)→(1698.778,3040.470). PAD link `["PAD_NET","e169","2","e33"]` → `PA15/SPI2_NSS`; absolute centre (1685.011,3123.604); rectangle 118.11 x 110.24 mil; clearance 0.353 | subthreshold, no overlap |
| 10 | pico2 LINE `e2008` / PAD `e37` | `GPIO15` / `3V3` | LINE layer 1, width 7, (1952.5,151.358)→(1952.5,57.5); PAD link `["PAD_NET","e25","4","e37"]` → `3V3`; absolute centre (1929.0,109.4); rectangle 60 x 120 mil; contact margin 0.0; the two-element, two-label island consists of this line and this pad | contact |
| 11 | esp32 PAD `e10` / PAD `e12` | `GND` / `OUTN` | PAD e10 link `["PAD_NET","e101","3","e10"]` → `GND`; PAD e12 link `["PAD_NET","e117","2","e12"]` → `OUTN`; both plated rectangular pads, enumerated overlap; same 2-label component | contact |
| 12 | esp32 PAD `e10` / PAD `e13` | `GND` / `$3N2454` | PAD e13 is the paired pad of component `e117`, pin 1 → `$3N2454`; bounding boxes separated; 0.195 mil gap; not co-island | subthreshold |
| 13 | logicpi VIA `e11745` / LINE `e18421` | `PA14/SWCLK` / `PA13/SWDIO` | VIA `e11745` declares `PA14/SWCLK`; LINE `e18421` layer 2, width 4 from (1991.021,2808.588) to (1991.021,2783.781); reported clearance exactly 6.0 (the threshold itself) | threshold boundary |
| 14 | pico2 VIA `e1692` / PAD `e12` | `3V3` / `$1N32723` | VIA `3V3`; PAD link `["PAD_NET","e11","2","e12"]` → `$1N32723`; absolute centre (688.319,371.601); gap 5.972 | subthreshold |
| 15 | skystar FILL `e10248` / PAD `e38` | `GND` / `PIN_IN_+5V` | FILL body has `netName=GND`, layer 1, round-cornered path command `[["R",500,-1040,45.9055,63.5,0,0]]`; PAD link `["PAD_NET","e0","A9B4","e38"]` → `PIN_IN_+5V`; pad lies inside the fill outline | direct fill/pad overlap, not a POUR |
| 16 | pico2 POUR `e109` / POUR `e111` | `VSYS` / `3V3` | POUR `e109`, `POUR3`, layer 1, `VSYS`: closed polygonal path through (490.2215,305) and (330.2645,240). POUR `e111`, `POUR4`, layer 1, `3V3`: second polygon meeting the first at the shared boundary (clearance 0.0); both are declared pours, so no pad-contained "margin" case applies | envelope ambiguity |
| 17 | esp32 LINE `e1257` / FILL `e1993` | `3V3` / `GND` | LINE layer 2, width 11.5354, (1930.427,303.150)→(1958.664,303.150); FILL `GND`, layer 2, rounded rectangle path `[["R",1978.3465,275.4921,61.0236,55.0197,0,0]]`; the line's centerline ends 0.148 mil from the fill boundary and does not cross it | subthreshold; centerline separation only, not a metal gap |
| 18 | esp32 VIA `e1507` / FILL `e1993` | `3V3` / `GND` | VIA `e1507` declares `3V3`; same FILL `e1993`, layer 2; reported negative clearance | direct via/fill overlap |
| 19 | liangshanpai VIA `e3413` / VIA `e6936` | `PC10` / `PC11` | Both via records `viaDiameter=18`, `holeDiameter=8`; centres (3576.154,1915.604) and (3589.039,1895.4); outer radii 9.0; centre distance 23.96 mil → radial gap 5.96 mil | subthreshold |
| 20 | skystar FILL `e29973` / POUR `e2616` | `AGND` / `GND` | FILL `e29973`, layer 2, `AGND`, rounded path `["R",-390.319,293.523,54.3185,49.3894,0,19.685]`; POUR `e2616`, `GND`, layer 2; fill wholly inside; margin 269.281 | not near boundary |

I also cross-checked the claim "PAD net comes from `PAD_NET`" directly in raw records for rows 6,7,8,9,10,11,12,14,15: all listed `PAD_NET` links resolve to the centre and name, and `netName` of the PAD body is empty in every one. The geometrically interesting consequence is that no PAD sample can be dismissed by `keepIsland`, `fineness`, or a missing anti-pad field.

## 9. What the 20 traces do and do not establish

The sample is a diagnostic set, not a random estimate. Its value is that each
one can be rechecked from the raw records it cites.

On the reported geometry axis the 20 split into three groups:

- **Direct intersections of non-POUR copper.** Four samples (#10, #11, #15,
  #18) are PAD/PAD, PAD/LINE, PAD/FILL, or VIA/FILL pairs whose declared
  envelopes intersect. These are ordinary foreign-net candidates; the checker's
  label rule is not derived from a netlist, so geometry alone cannot prove
  they are errors.
- **POUR-envelope intersections.** Nine samples (1, 2, 3, 5, 6, 7, 8, 16, 20)
  involve a POUR whose declared envelope encloses or crosses the other
  element. The solid `FILL`/`POUR` pair (#20) is the only one of the nine whose
  foreign shape is already a finished fill; the rest are still bounded by a
  `POUR`, which is intent.
- **Reported-clearance cases.** Seven samples report a positive clearance no
  greater than 6.0 mil: #4 (5.181), #9 (0.353), #12 (0.195), #13 (6.000),
  #14 (5.972), #17 (0.148) and #19 (5.963). #13 sits exactly on the threshold
  and remains HARD; the threshold is not slackened or rounded. Three are at
  or above 5.96 mil (#13, #14, #19). None is a zero-distance contact in the
  reported metric; the 0.148 pair (#17) is a line/fill relation whose
  reported distance is centerline-to-boundary and is not reduced by the line
  width, so it must not be read as a 0.148-mil metal gap.

Two of these categories are close to the "spacing noise floor" failure mode
that a blanket 0.1-mil tolerance would create: #17 is 0.148 mil, #12 is
0.195 mil, #9 is 0.353 mil. Rounding these to zero would silently erase
sub-mil clearance violations, so the report keeps them visible.

On the semantic axis, the samples do not establish any of the following:
that a co-island contact must have merged nets; that a PAD is necessarily
"inside" a POUR because the rect is close; or that a fill rectangle
endorses the canvas around it. A `POUR` that contains a pad cannot be read as
"safe" merely because the pad's area does not protrude outside the outline;
the state of that pad's anti-pad is unknowable from this file.

The single label `keepIsland` is especially weakly constrained: it is `false`
in the sample, but the value is not used as a geometric test anywhere in this
experiment. `fineness` is likewise a style parameter, not a cutout record.

## 10. Negative controls and proposed disposition rules

No production behavior is changed by this proposal. The following predicates
are written as evidence gates that could annotate or route existing reviews;
each one is defined so that a known hard case remains hard.

1. **C1 - not co-island is not exoneration.** Predicate: a finding whose
   endpoints are in different copper components is not automatically safe.
   Control: sample #12 (PAD/PAD, 0.195 mil) and #14 (VIA/PAD, 5.972 mil)
   are non-co-island and are not cleared by any island filter.
2. **C2 - co-island is not same-net.** Predicate: `edges.find(a) == edges.find(b)`
   may annotate connectivity but must not merge `net_a` and `net_b` or remove
   the finding. Control: samples #11 and #15 are co-isolated with distinct
   declared nets and remain distinct; clearing them because "same copper"
   would erase 2,577 findings wholesale.
3. **C3 - no rounding below 6.0 mil.** Predicate: keep every `0 < d <= 6.0`
   finding; do not round decimals to one decimal or drop sub-mil values.
   Control: #13 has `d = 6.000` (reported, not silently clipped), #19 is
   5.963 mil, #14 is 5.972 mil, #17 is 0.148 mil.
4. **C4 - no "inside means safe" shortcut for POUR.** Predicate: a `POUR`
   field does not by itself move a finding to WARN; the existing
   `containment_margin >= pour_clearance` test is the only approved
   downgrade and must remain unchanged. Control: #7 has margin 5.905 and is
   left HARD; #3 has 0.779 and is left HARD; applying a blanket 5-mil rule
   would change both without any geometric basis.
5. **C5 - no `fineness`/`keepIsland` inference.** Predicate: these fields do
   not participate in geometry and are not cutout symbols. Control: all 60
   POUR records in the corpus are `keepIsland=false`, so a rule keyed on the
   value would either empty or over-reach; neither happens.
6. **C6 - PAD nets come from `PAD_NET`.** Predicate: never substitute the
   PAD's own `netName` (empty in all seven files) or a neighbouring pad's net.
   The link-based resolver matches every sampled PAD; a spatial-neighbor fallback
   would be a different, unproven guess.
7. **C7 - no label aliasing.** Predicate: `GND`/`AGND` remain distinct; the
   report does not normalize them. If they should be aliases, that is an
   external schematic decision, not a geometric clearance rule.

Under this proposal, **post-disposition there are still 2,767 HARD findings**.
The proposal deliberately does not manufacture a clean-down count: the only
automated filters that would be both safe and applicable are metadata-bearing
annotations, not label removals.

## 11. Limits

- `.epru` is not a netlist and not a fabrication-ready layer stack. A declared
  net identity is not the same as an electrical net; no test here can prove
  that a signal name or pad alias is correct.
- One `.epru` gives no layering beyond explicit `layerId`s. `VIA` records do not
  carry explicit begin/end layer fields; the loader treats each via as a
  through-hole spanning all declared copper layers. The conclusions do not
  depend on that conservative modelling choice: no finding pair is classified
  by an event at the via instead of its own layer set.
- `POURED` records are local shape dumps. Without a transform field or board
  placement, the fill cannot be reconstructed in board space; the absence of
  such a field is a non-identifiability result, not a negative measurement.
- The 60-record POUR inventory and the 1,049-POUR-side count are from this
  snapshot, not a view of a continuous edit history.
- The 20-finding sample is stratified, not drawn at random. Its percentages are
  deliberately not estimates of population rates.

## 12. Reproduction

```sh
PYTHONPATH=src python3 tools/hard7_analysis.py
```

This writes `reports/hard7_islands.csv`, `reports/hard7_findings.csv`, and
`reports/hard7_analysis.json`. The census and trace support files are
regenerate-only catalogs; none of them modifies source files or changes a
finding level. The 6.0 mil spacing and 6.0 mil pour-clearance settings are
unchanged, and the production code was not edited.
