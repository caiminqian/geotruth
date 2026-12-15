# HARD6 discriminating experiment: layer, endpoint, and net evidence for the 2,767 residual HARD findings

- Analysis date: 2026-12-15
- Baseline: current `check3` tree at `4839f1a` (the HARD5 analysis commit). No production file, threshold, or finding level was changed.
- Corpus: the seven real boards in `../corpus-files` (`corpus/manifest.csv`); 2,767 HARD findings in total.
- Reproduce: `PYTHONPATH=src python3 tools/hard6_experiment.py --corpus ../corpus-files` (the script defaults to the same corpus directory when run from the repository).

## 1. Bottom line

1. **Layer mapping (H3) does not explain the residual as a cross-layer error.** All 2,767 HARD pairs are touching or spaced on at least one common physical copper layer. The cross-layer count is **0**; there are no finding pairs with disjoint or unknown layer sets. There are 382 findings involving a via, but a via's all-layer record is a common connector, not a cross-layer comparison.
2. **The ordinary form of net-attribution error (H2) is not visible in the labels.** Every one of the 2,767 findings has two non-empty, distinct net strings. 2,113 PAD-side occurrences were independently matched to the raw PAD record and PAD_NET entry by both absolute center and net name; no mismatch occurred. Every LINE, VIA, POUR, and FILL side matched its declared net field (no missing or conflicting labels).
3. **Line/PAD endpoint containment is substantial for the overlap subset**, but it is not constant: 478 of 770 LINE-PAD overlaps (62.1%) have at least one LINE endpoint inside the PAD outer outline; the table in section 4 separates the categories. Eleven LogicPI cases are wholly inside a drilled hole, so outer-outline containment is not the same as copper-ring contact. LINE-POUR overlaps are 508 of 508 (100%) inside the POUR envelope, so their endpoint test is not discriminating.
4. **A label-blind union-find cannot manufacture a same-net conclusion.** If net labels are preserved, no HARD pair can be classified "same-net" because the checker only emits pairs whose exact strings differ; the result is 0 same, 2,767 foreign. If labels are discarded, 2,577 of 2,767 HARD pairs lie in one connected copper island; but a touching pair is itself the contact edge, and large copper islands contain many distinct labels (one LogicPI component has 10,910 elements carrying 239 labels). That co-island fact is not evidence that the declared nets are one net.
5. The data is therefore **not consistent with H3 as a mass mechanism**, and it provides **no positive signal for the structural version of H2** (missing, empty, duplicated, or mis-assigned labels). It does not prove the checker's electrical labels are physically correct; that stronger question needs netlist-level evidence not present in `.epru`. At the level these tests can reach, the results favor the "separate, same-layer, non-empty labels" reading of the findings rather than a systematic layer or label-mapping bug.

## 2. Method and exact definitions

`tools/hard6_experiment.py` loads `check3.load_elements()` and then calls `check3.scan_elements()` with the unchanged defaults (`min_spacing=6.0 mil`, `pour_clearance=6.0 mil`). It filters `finding.level == "HARD"`. Only that run's findings are used; none are reclassified.

1. **Layer relation.** A pair is **same-layer** when the inherited `layers_a` and `layers_b` sets intersect. It is **cross-layer** only when both sets are known and disjoint. A missing layer set would be counted as `unknown`; there are none. The implementation counts a physical via's multi-layer set as common coverage, not as a cross-layer pair.
2. **Endpoint containment.** For a LINE–PAD or LINE–POUR pair, the LINE and target are resolved by primitive id plus declared net and center (PAD ids repeat across footprint instances). For polygon targets, containment uses `check3._point_in_polygon()` on the LINE endpoint; body crossing is detected by edge intersection. For circular PADs, containment means distance to the center is at most the outer radius; a distinct `hole` flag records a case where the whole LINE is inside the drilled hole rather than the annular copper. Spacing-only pairs (positive clearance) are reported separately and are not part of the overlap denominator. The overlap denominator below is `clearance <= 0`; the most negative LINE-PAD clearance in this corpus is `-2.47 mil`, so no LINE case in that denominator falls outside the 6-mil band.
3. **Net concordance.** Net strings are taken from the finding detail and then checked against the raw records. LINE, VIA, POUR, and FILL carry `netName` on their records. PAD records in this corpus have no direct `netName`; their net is carried by `PAD_NET` (`["PAD_NET", component, padNumber, localPadId]` plus `{"padNet": ...}`). The independent PAD check reconstructs the absolute pad center from the component placement and compares both that center and the PAD_NET value with the finding. The test does not normalize or merge names; `GND`, `AGND`, `GND_SENSE`, etc. remain distinct because they are distinct source labels.
4. **Connectivity reconstruction.** A union-find merges every pair of copper elements that touch within a layer, using `check3._distance()` at `EPS=1e-6`. A via is one element whose `layers` tuple contains all copper layers; its contact with another copper element therefore stitches the layers at that via. Elements are only compared when their layer sets intersect (or one set is empty). The resulting connected component is a physical copper island. It is explicitly not used as an electrical net: a contact is both the object under test and the edge that would merge components, so a co-island result after the fact cannot distinguish "correctly tolerated same-net connection" from "a cross-net overlap". The label-preserving alternative (union only when labels are equal) is also not informative for HARD pairs because HARD pairs are by construction not equal-label pairs; the reported 0 is the same forced exclusion, not a test that discovered a hidden identity.

`__hypotheses` are evaluated explicitly; levels are unchanged.

## 3. Result 1: same layer versus cross layer

| board | HARD | same layer | cross layer | unknown layer | via involved |
|---|---:|---:|---:|---:|---:|
| `logicpi-fpga-g1` | 1,315 | 1,315 | 0 | 0 | 307 |
| `esp32-s3` | 483 | 483 | 0 | 0 | 21 |
| `gd32e230` | 404 | 404 | 0 | 0 | 8 |
| `cooleasy-pico2` | 182 | 182 | 0 | 0 | 12 |
| `liangshanpai` | 191 | 191 | 0 | 0 | 21 |
| `liangshanpai-skystar` | 123 | 123 | 0 | 0 | 6 |
| `stm32f103c8t6` | 69 | 69 | 0 | 0 | 7 |
| **total** | **2,767** | **2,767** | **0** | **0** | **382** |

All reported layer IDs are physical copper IDs present in the PCB layer table (`1`, `2`, `15`–`18` where applicable). The several dozen `SIGNAL` entries named `Inner1`… in the layer table are not carrying copper geometry in these files; no element geometry lies on those placeholder IDs, and the layer relation above uses the actual element records. The via count is not a cross-layer signal: a via is a through-hole whose layer set intersects both of its neighbours; it connects the two layers rather than comparing them as unrelated planes.

A caveat: this test proves that the current per-pair layer filter is not mixing disjoint copper layers. It cannot independently prove that an element's recorded layer id is the physically correct one; the source supplies no second layer-identifier to cross-check. It also does not exercise `check3`'s separate POUR containment heuristic. The H3 hypothesis as stated ("elements compared across non-copper layers or arbitrary different layers") is not supported by the data.

## 4. Result 2: endpoint containment for LINE–PAD and LINE–POUR overlaps

The table counts only findings with non-positive clearance (overlap/contact). Positive-clearance spacing findings are excluded from the denominator. "Both" and "one" mean an endpoint is inside the target's outer outline; "in drilled hole" is a subset where the entire LINE lies in the PAD's hole circle, not on the copper annulus. `no-int` is a geometric residual; these are 3 in `esp32-s3` and none in the other boards.

| board | LINE–PAD overlap n | both endpoints | one endpoint | body crosses | no-int | of which wholly in hole | LINE–POUR overlap n | both | one | body crosses |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `cooleasy-pico2` | 11 | 1 | 4 | 6 | 0 | 0 | 35 | 5 | 30 | 0 |
| `esp32-s3` | 132 | 2 | 42 | 85 | 3 | 0 | 112 | 29 | 83 | 0 |
| `gd32e230` | 228 | 8 | 120 | 100 | 0 | 0 | 56 | 12 | 44 | 0 |
| `liangshanpai` | 42 | 2 | 20 | 20 | 0 | 0 | 65 | 1 | 64 | 0 |
| `liangshanpai-skystar` | 31 | 13 | 18 | 0 | 0 | 0 | 49 | 19 | 30 | 0 |
| `logicpi-fpga-g1` | 311 | 64 | 172 | 64 | 0 | 11 | 166 | 50 | 116 | 0 |
| `stm32f103c8t6` | 15 | 0 | 1 | 14 | 0 | 0 | 25 | 9 | 16 | 0 |
| **total** | **770** | **90** | **377** | **289** | **3** | **11** | **508** | **125** | **383** | **0** |

Ceiling arithmetic: 770 = 90 both + 377 one + 289 body-cross + 3 no-intersection + 11 both-in-hole. Thus outer-outline endpoint containment is (90 + 377 + 11) / 770 = **478/770 = 62.1%**. If the 11 fully-in-hole cases are excluded as not copper-ring contact, the unambiguous ceiling is 467/770 = **60.6%**; one-endpoint cases may separately fall in a hole and are not split. LogicPI is 64 both + 172 one + 11 hole = 247/311 = 79.4% outer containment (64+172 = 236/311 = 75.9% excluding the hole cases). `esp32-s3` is 33.3%, `cooleasy-pico2` 45.5%, `gd32e230` 56.1%, `liangshanpai` 52.4%, `liangshanpai-skystar` 100%, and `stm32f103c8t6` 6.7%.

LINE–POUR is uniformly 100%: every non-positive LINE-POUR pair has at least one endpoint inside the POUR polygon, and in most cases the whole LINE is inside. The absence of a body-cross row is not evidence that POURs are safe; it is a geometrical consequence of how these particular centrelines meet the declared pour envelopes. It also does not turn a declared POUR into finished copper.

## 5. Result 3: net names, PAD_NET, and empty labels

The PAD side count here is 2,113; every one matched an independently reconstructed PAD instance on both center and net. The LINE/VIA/POUR/FILL side checks found zero missing declarations and zero mismatched values; the full side count is 5,534 declarations (two sides per finding). `0/2,767` have one empty side and `0/2,767` have both nets empty. The apparent empty-net issue is not present in these findings.

| board | LINE records | LINE with net | VIA records | VIA with net | PAD records | PAD raw `netName` non-empty | PAD_NET links | empty PAD_NET | POUR records | POUR with net | FILL records | FILL with net |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `cooleasy-pico2` | 796 | 796 | 149 | 149 | 364 | 0 | 293 | 3 | 16 | 16 | 49 | 0 |
| `esp32-s3` | 1,532 | 1,532 | 216 | 216 | 305 | 0 | 640 | 43 | 11 | 11 | 15 | 14 |
| `gd32e230` | 745 | 745 | 79 | 79 | 281 | 0 | 360 | 8 | 4 | 4 | 0 | 0 |
| `liangshanpai` | 2,438 | 2,438 | 429 | 429 | 1,266 | 0 | 593 | 46 | 9 | 9 | 4 | 4 |
| `liangshanpai-skystar` | 1,800 | 1,800 | 686 | 686 | 332 | 0 | 462 | 4 | 4 | 4 | 22 | 22 |
| `logicpi-fpga-g1` | 9,522 | 9,522 | 697 | 697 | 783 | 0 | 1,205 | 65 | 12 | 12 | 48 | 48 |
| `stm32f103c8t6` | 464 | 464 | 85 | 85 | 150 | 0 | 175 | 3 | 4 | 4 | 0 | 0 |
| **total** | **17,297** | **17,297** | **2,341** | **2,341** | **3,481** | **0** | **3,728** | **172** | **60** | **60** | **138** | **88** |

Important structural point: the PAD column's constant zero is not missing attribution. These `.epru` files keep PAD net names in PAD_NET, not in the PAD's own `netName`; the checker's resolver follows exactly that declaration. For the 2,113 PAD sides in HARD findings, every instance was rebuilt from `COMPONENT` placement + footprint-local PAD center + the relevant `PAD_NET` link, and every one matched the reported center and name. PAD_NET's 172 empty links (4.6% of 3,728 links) are pads without a declared net; they are not represented by a HARD finding because the checker correctly does not invent an alias for an empty PAD_NET. They do not explain the HARD set.

All 2,767 finding pairs have different existing net strings. That is an invariant of the checker (it skips `a.net == b.net` before emitting a finding), not independent proof of wrong routing; it cannot be used to distinguish a mislabeled pair from a genuine different-net pair. 603 of the 5,534 side labels (10.9%) are `$`-prefixed auto-generated identifiers; this is a meaningful fraction of real schematic net names, not an anonymous-label condition. No alias normalization was attempted; normalizing `GND` versus `AGND`, for example, would introduce exactly the kind of unstated electrical assumption this experiment is meant to avoid.

## 6. Result 4: geometric connectivity reconstruction

The union-find scan found 2,535 copper islands across seven boards, 32,134 touching element pairs, and 693 components with more than one element. The largest component is already alarming for any naive "same net" interpretation: LogicPI has one 10,910-element component containing 239 distinct declared net labels. Similar large components exist in the other planes (e.g., 1,650 elements and 72 labels in `liangshanpai`). These are cases where POUR/FILL planes and repeated pad/via contacts tie many named nets into one geometric object; that is exactly why unqualified union-find cannot equate a component with a net.

Per board:

| board | HARD | copper components | largest component | components >= 10 | multi-net components | max labels in one component | HARD pairs in same copper island | HARD pairs not co-island |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `logicpi-fpga-g1` | 1,315 | 132 | 10,910 | 9 | 10 | 239 | 1,274 | 41 |
| `esp32-s3` | 483 | 227 | 1,631 | 18 | 14 | 93 | 449 | 34 |
| `gd32e230` | 404 | 55 | 588 | 26 | 8 | 25 | 364 | 40 |
| `liangshanpai` | 191 | 322 | 1,650 | 31 | 3 | 72 | 178 | 13 |
| `liangshanpai-skystar` | 123 | 1,259 | 927 | 12 | 7 | 49 | 110 | 13 |
| `cooleasy-pico2` | 182 | 345 | 529 | 3 | 4 | 31 | 139 | 43 |
| `stm32f103c8t6` | 69 | 195 | 290 | 3 | 6 | 23 | 63 | 6 |
| **total** | **2,767** | **2,535** | 10,910 | 102 | 52 | 239 | **2,577** | **190** |

`2,577/2,767 = 93.1%` of HARD pairs are co-island; that is a mechanical consequence of the geometry, not evidence that the two declared nets are the same. The 190 non-co-island rows are the ones not connected by any other path in this reconstruction; they are not evidence of foreign nets either, and the analysis does not relabel them. The table's useful negative result is the failure of the label-blind alternative: a single component frequently contains hundreds of names, so component membership cannot be promoted to net identity.

## 7. The requested 2x2 reconciliation

Using the strict interpretation that a reconstructed net label must be the same declared string (no alias assumption), there are zero same-net pairs because every HARD pair is, by construction, a distinct-string pair. The per-board and total 2x2 is therefore:

| board | same-layer / same-net | same-layer / foreign-net | cross-layer / same-net | cross-layer / foreign-net | total |
|---|---:|---:|---:|---:|---:|
| `cooleasy-pico2` | 0 | 182 | 0 | 0 | 182 |
| `esp32-s3` | 0 | 483 | 0 | 0 | 483 |
| `gd32e230` | 0 | 404 | 0 | 0 | 404 |
| `liangshanpai` | 0 | 191 | 0 | 0 | 191 |
| `liangshanpai-skystar` | 0 | 123 | 0 | 0 | 123 |
| `logicpi-fpga-g1` | 0 | 1,315 | 0 | 0 | 1,315 |
| `stm32f103c8t6` | 0 | 69 | 0 | 0 | 69 |
| **total** | **0** | **2,767** | **0** | **0** | **2,767** |

This table is not a finding that 2,767 nets are electrically different; it records that no pair can be relabeled same without an extra alias/shunt declaration. The label-blind reconstruction points the other way—but for the opposite reason: 2,577 pairs sit in one copper island, yet those islands coexist with many other labels and are frequently large planes. Neither extreme is a net-identity verdict. The defensible test result is the combination: (a) every pair is same-layer, (b) every side has a non-empty label, (c) raw label sources agree with the emitted labels, and (d) no direct signal of PAD/net duplication was found. That combination removes the simple H2 mechanisms of missing labels and gross layer mixing; it does not establish true electrical connectivity.

## 8. Verdict on H2 / H3 / checker-right

**H3 (layer mapping) is the weakest explanation of the residual.** A cross-layer pairing would produce pairs with disjoint layer sets; there are none. The one structural layer caveat is that VIA records carry no explicit start/end layer in these files; the checker treats each via as a through-hole spanning all copper layers. That is a conservative modelling choice shared by every board, but it does not turn a pair into a cross-layer comparison. The large population of `SIGNAL` names in the layer table is a naming artefact; none of those names carries geometry in the measured pairs.

**The narrow H2 claim—systematic missing or scrambled net attribution—is not supported.** PAD-side labels resolve to both the correct absolute pad location and the correct PAD_NET value for all 2,113 observed sides. LINE, VIA, POUR, and FILL sides show zero raw-field mismatches or missing declarations. There are no empty findings-side labels. This is not proof that every net name is electrically right: distinct strings can be aliases, and a pad/plane can be misnamed in the source. But none of the cheap, mechanical failure modes that can "mass-clear" the residual are present, and the PAD side is systematically resolved from a richer link structure rather than from a guess. The 172 empty PAD_NET links in the corpus are real unresolved pads, but none enters a HARD pair; they therefore do not explain this finding set.

**Checker-right is the hypothesis most consistent with the observed data, but it is only a partial verdict.** The findings are overwhelmingly same-layer, non-empty, distinct-label contacts or sub-threshold spacings; that is exactly what a genuinely routed board with different nets would look like. The experiment does not prove each is electrically foreign: a label can be wrong even when internally consistent. It also does not prove the boards are legal—only that the residual is not a crude layer or label-allocator artifact. The LINE-PAD endpoint pattern—many contacts have an endpoint inside a pad, but many cross the body—is compatible with both genuine shorts and mislabeled routing; geometry alone cannot separate them. For that reason, the strong conclusion is not "all 2,767 are real shorts", but "the data do not support H3 or the simple label-attribution version of H2, and the pair population is geometrically homogeneous enough that label and layer repair is not the obvious next route to a mass reduction."

## 9. Reproduction and scope

- `PYTHONPATH=src python3 tools/hard6_experiment.py` defaults to the same `../corpus-files` corpus used here; pass `--corpus ../corpus-files` explicitly to reproduce this run. The script loads the same `check3` implementation and emits a JSON object with the per-board counters above and additional diagnostics.
- No source file, threshold, or finding level was changed. `HARD6_EXPERIMENT.md` is the added report; `tools/hard6_experiment.py` is the read-only measurement script. The generated union-find timing is not used for scoring.
- The experiment only measures evidence present in `.epru`; it cannot recover the missing schematic/interface netlist. A definitive "same-net" test would need a CAD connectivity authority or manual netlist adjudication, not another geometric pass. The raw line/plane values are the universe of attribution evidence here.
